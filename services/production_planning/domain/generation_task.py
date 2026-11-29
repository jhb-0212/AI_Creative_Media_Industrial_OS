"""GenerationTask 聚合根（生成任务记录，R16-D3）。

对齐契约：
- contracts/schemas/object_schemas.schema.json#GenerationTask；
- contracts/state_machines/state_machines.yaml → objects → GenerationTask
  （REQUESTED → SUCCEEDED / FAILED 归 GENERATION.REQUEST；
   REQUESTED↔RUNNING、RUNNING→SUCCEEDED/FAILED 四条租约边归 GENERATION.PROCESS）。

两种执行模式共存：
- 同步（R16 MVP）：GENERATION.REQUEST 校验通过后创建 REQUESTED 并同事务推进终态；
- 异步（Phase 2）：任务停在 REQUESTED，由 Worker 持租约领取 → RUNNING，租约到期
  退回 REQUESTED 以便重新领取。

租约为什么必须落在聚合根：租约是「谁有权推进这个任务」的唯一事实。放在 Worker
进程内存里，进程一崩就无从判断任务是被持有还是被遗弃；放在表里才能靠
``lease_expires_at`` 与 ``lease_owner`` 判出「过期可回收」。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from packages.errors.error_codes import DomainError, ErrorRegistry
from packages.shared.entity import Entity
from services.production_planning.domain.enums import GenerationTaskStatus
from services.production_planning.domain.state_machine import (
    GENERATION_PROCESS_ACTION,
    GENERATION_TASK_LIFECYCLE,
)

_OWNER_MODULE = "production-planning"


def _blank(value: str) -> bool:
    return value is None or not str(value).strip()


@dataclass
class GenerationTask(Entity):
    """生成任务记录（REQUESTED 出生，SUCCEEDED/FAILED 终态）。"""

    ENTITY_TYPE = "GenerationTask"

    owner_module: str = _OWNER_MODULE

    generation_task_id: str = ""
    project_id: str = ""
    shot_id: str = ""
    shot_revision_id: str = ""
    production_route_ref: str = ""
    model_adapter_ref: str = ""
    constraint_snapshot_id: str = ""
    budget_ref: str = ""
    prompt_ref: str = ""
    # 生成输入快照引用（ADR-R47）：内部字段，不进响应；与 prompt_ref 的等式由
    # 领域层与库层 CHECK 双重保证（内联任务为 None）。
    generation_spec_id: str | None = None
    status: GenerationTaskStatus = GenerationTaskStatus.REQUESTED
    # 租约三元组：谁持有、何时到期、领取过几次。第三项用于「同一任务被反复领取
    # 却始终失败」的识别——只看状态看不出是首次执行还是第 9 次崩。
    lease_owner: str = ""
    lease_expires_at: datetime | None = None
    attempt_count: int = 0
    # 产物引用：SUCCEEDED 时落库。QC 待检队列和失败补偿扫描都靠它把「任务」
    # 映射到「待检资产」；只放在 Worker 内存里，进程一崩就再也查不回产物。
    asset_version_id: str = ""
    quality_profile_version: str = ""
    # 组织归属：随任务事实下传给 QC，供其建立组织上下文（None = 租户级项目）。
    organization_id: UUID | None = None

    def __post_init__(self) -> None:
        super()._validate_envelope()
        self.generation_task_id = self.generation_task_id.strip() or self.entity_id
        for name in (
            "generation_task_id",
            "project_id",
            "shot_id",
            "shot_revision_id",
            "production_route_ref",
            "model_adapter_ref",
            "constraint_snapshot_id",
            "budget_ref",
            "prompt_ref",
        ):
            if _blank(getattr(self, name)):
                raise DomainError(ErrorRegistry.VALIDATION_ERROR, detail=f"{name} 不能为空")
        for name, max_len in (
            ("generation_task_id", 64),
            ("project_id", 64),
            ("shot_id", 64),
            ("shot_revision_id", 64),
            ("production_route_ref", 64),
            ("model_adapter_ref", 128),
            ("constraint_snapshot_id", 128),
            ("budget_ref", 128),
            ("prompt_ref", 200),
        ):
            if len(getattr(self, name)) > max_len:
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail=f"{name} 长度超过上限 {max_len}",
                )

        if self.generation_spec_id:
            if self.prompt_ref != f"genspec:{self.generation_spec_id}":
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail=(
                        "prompt_ref 与 generation_spec_id 不一致：规格任务的引用必须是 "
                        f"'genspec:{self.generation_spec_id}'，实际 {self.prompt_ref!r}"
                    ),
                )
        elif not self.prompt_ref.startswith("inline:"):
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail=(
                    f"无规格引用的任务只允许 inline 提示词，实际 prompt_ref={self.prompt_ref!r}"
                ),
            )

    def transition_to(
        self,
        target: GenerationTaskStatus,
        audit_ref: str,
        action: str,
    ) -> GenerationTask:
        """执行 REQUESTED → SUCCEEDED / FAILED，终态不可原地复活。"""
        GENERATION_TASK_LIFECYCLE.edge_owned_by(self.status, target, action)
        self.status = target
        if target in (GenerationTaskStatus.SUCCEEDED, GenerationTaskStatus.FAILED):
            # 终态释放租约：留着过期时间会让「已完成」看起来仍被某个 Worker 持有。
            self.lease_owner = ""
            self.lease_expires_at = None
        self._advance_version(audit_ref)
        return self

    # ---- 租约（GENERATION.PROCESS）---------------------------------------- #

    def require_lease_owner(self, worker_id: str, now: datetime | None = None) -> None:
        if self.status is not GenerationTaskStatus.RUNNING:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=f"任务当前为 {self.status.value}，不存在有效租约",
            )
        if self.lease_owner != worker_id:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail="租约不属于该 Worker：只有持有者才能续租或终结",
            )
        # 过期即失效：回收扫描是周期性的，从「到期」到「被扫到」之间存在空窗。
        # 只比对 owner 不比对时间，旧 Worker 就能在这个空窗里续租或终结，
        # 把本该重领的任务变成「由已失去租约的人写入的结果」。
        if self.lease_expires_at is None:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail="租约为 RUNNING 却缺少到期时间，无法判定是否仍有效",
            )
        moment = now or datetime.now(UTC)
        if moment >= self.lease_expires_at:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=(
                    f"租约已于 {self.lease_expires_at.isoformat()} 过期，"
                    "必须先重新领取才能续租或终结"
                ),
            )

    def claim(
        self,
        worker_id: str,
        lease_expires_at: datetime,
        audit_ref: str,
    ) -> GenerationTask:
        """REQUESTED → RUNNING：领取即落租约，并累加领取次数。"""
        if not worker_id.strip():
            raise DomainError(ErrorRegistry.VALIDATION_ERROR, detail="worker_id 不能为空")
        # 状态只能经 transition_to 改：直接赋值会让「有推进 ⇒ 有事实行」失效，
        # 审计表就永远查不到这次领取（DATA-4）。
        self.transition_to(GenerationTaskStatus.RUNNING, audit_ref, GENERATION_PROCESS_ACTION)
        self.lease_owner = worker_id
        self.lease_expires_at = lease_expires_at
        self.attempt_count += 1
        return self

    def attach_product_refs(
        self,
        asset_version_id: str,
        quality_profile_version: str,
    ) -> GenerationTask:
        """登记产物引用（不改状态、不推版本）。

        T3 从登记回执取值，调用方必须是已核验回执的服务；状态校验由
        ``bind_registration_result`` 负责，这里只保证引用本身非空且不超长。
        """
        asset_version_id = (asset_version_id or "").strip()
        quality_profile_version = (quality_profile_version or "").strip()
        if not asset_version_id:
            raise DomainError(ErrorRegistry.VALIDATION_ERROR, detail="asset_version_id 不能为空")
        if not quality_profile_version:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR, detail="quality_profile_version 不能为空"
            )
        for name, value in (
            ("asset_version_id", asset_version_id),
            ("quality_profile_version", quality_profile_version),
        ):
            if len(value) > 64:
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail=f"{name} 长度超过上限 64",
                )
        self.asset_version_id = asset_version_id
        self.quality_profile_version = quality_profile_version
        return self

    def await_asset_registration(
        self, worker_id: str, audit_ref: str, action: str
    ) -> GenerationTask:
        """T1：RUNNING → AWAITING_ASSET_REGISTRATION，释放租约但不宣称成功。

        资产 ID 此时还不存在——它由资产域 T2 回执给出。若在这里顺便绑定产物引用
        并推 SUCCEEDED，就等于把 Worker 的声明当成了登记事实，正是 ADR-R42 C1/C3
        要根治的自报成功。
        """
        self.require_lease_owner(worker_id)
        self.transition_to(GenerationTaskStatus.AWAITING_ASSET_REGISTRATION, audit_ref, action)
        self.lease_owner = ""
        self.lease_expires_at = None
        return self

    def bind_registration_result(
        self,
        asset_version_id: str,
        quality_profile_version: str,
        audit_ref: str,
        action: str,
        target: GenerationTaskStatus,
    ) -> GenerationTask:
        """T3：只有登记回执才能给出产物引用并推进终态。

        ``action`` 是事件名（不是 Worker action）：状态机据此证明终态入口来自
        回执消费，而不是任何一侧的自报。
        """
        if self.status is not GenerationTaskStatus.AWAITING_ASSET_REGISTRATION:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=(f"任务当前为 {self.status.value}，只能从等待登记态接受回执终态"),
            )
        self.attach_product_refs(asset_version_id, quality_profile_version)
        self.transition_to(target, audit_ref, action)
        return self

    def reject_from_registration(self, audit_ref: str, action: str) -> GenerationTask:
        """T3 拒绝分支：登记回执证明产物不可登记，不能绑定资产引用。"""
        if self.status is not GenerationTaskStatus.AWAITING_ASSET_REGISTRATION:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=f"任务当前为 {self.status.value}，只能从等待登记态接受拒绝回执",
            )
        self.transition_to(GenerationTaskStatus.FAILED, audit_ref, action)
        return self

    def renew(
        self,
        worker_id: str,
        lease_expires_at: datetime,
        audit_ref: str,
    ) -> GenerationTask:
        """延长租约：不迁移状态，只刷新到期时间（长期任务的心跳）。"""
        self.require_lease_owner(worker_id)
        if lease_expires_at <= (self.lease_expires_at or lease_expires_at):
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR, detail="新租约到期时间必须晚于当前到期时间"
            )
        self.lease_expires_at = lease_expires_at
        self._advance_version(audit_ref)
        return self

    def release_expired(self, now: datetime, audit_ref: str) -> GenerationTask:
        """RUNNING → REQUESTED：租约过期退回，任务可被重新领取。

        判据只看 ``lease_expires_at`` 与当前时间：谁持有不重要——持有者已经沉默，
        沉默就是遗弃。
        """
        if self.status is not GenerationTaskStatus.RUNNING:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=f"任务当前为 {self.status.value}，无可回收的租约",
            )
        if self.lease_expires_at is None or self.lease_expires_at > now:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED, detail="租约尚未到期，不可回收"
            )
        self.transition_to(GenerationTaskStatus.REQUESTED, audit_ref, GENERATION_PROCESS_ACTION)
        self.lease_owner = ""
        self.lease_expires_at = None
        return self

    def to_dict(self) -> dict[str, Any]:
        data = self._envelope_dict()
        data.update(
            {
                "generation_task_id": self.generation_task_id,
                "project_id": self.project_id,
                "shot_id": self.shot_id,
                "shot_revision_id": self.shot_revision_id,
                "production_route_ref": self.production_route_ref,
                "model_adapter_ref": self.model_adapter_ref,
                "constraint_snapshot_id": self.constraint_snapshot_id,
                "budget_ref": self.budget_ref,
                "status": self.status.value,
                "lease_owner": self.lease_owner,
                "lease_expires_at": (
                    self.lease_expires_at.isoformat() if self.lease_expires_at is not None else None
                ),
                "attempt_count": self.attempt_count,
                "asset_version_id": self.asset_version_id,
                "quality_profile_version": self.quality_profile_version,
                # ``prompt_ref`` 与 ``generation_spec_id`` **不进** ``to_dict``：
                # 二者都是内部引用，响应形状由冻结契约声明（契约已移除
                # prompt_ref，也未登记 generation_spec_id）。Worker 通过仓储
                # 读取，不依赖响应。
                # 组织归属**不进** ``to_dict``：``GenerationTask`` 的响应形状由
                # 冻结契约声明（契约里没有这个字段），加进去就是「先实现后补
                # 契约」的字段漂移。它是内部事实，只随仓储映射与端口传递。
            }
        )
        return data


__all__ = ["GenerationTask"]
