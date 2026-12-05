"""GenerationTask 应用服务（生成请求 + 异步租约，R16-D3 / Phase 2 §1）。

请求与执行是两个事实，两个入口
------------------------------
``request_generation`` 只创建任务（停在 REQUESTED）；执行结果由持有租约的
执行器经 ``claim`` → ``finish`` 提交。请求方不能声明「成功了」——执行结果是
执行事实，不是请求参数。

为什么租约操作全部走本服务而不是端点里直接改字段
--------------------------------------------------
每一次租约变更（领取 / 续租 / 终结 / 到期回收）都必须同时留下状态事实与事件。
散在端点里写，任何一处漏发事件都不会被闸门发现；走 ``advance_status`` /
``save_versioned_entity`` 这两条唯一入口，写事件不是「记得写」，而是结构上无法跳过。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from packages.errors.error_codes import DomainError, ErrorRegistry
from packages.shared.event_payloads import stamp_event_payload
from packages.shared.quality_profile import require_quality_profile
from packages.shared.storage_locator import parse_locator, validate_locator_or_raise
from packages.shared.transition import advance_status, save_versioned_entity
from services.production_planning.domain.artifact_manifest import ArtifactManifest
from services.production_planning.domain.enums import (
    ArtifactManifestStatus,
    GenerationTaskStatus,
)
from services.production_planning.domain.generation_spec import GenerationSpec, derive_spec
from services.production_planning.domain.generation_task import GenerationTask
from services.production_planning.domain.state_machine import (
    ASSET_REGISTRATION_COMPLETED_EVENT,
    ASSET_REGISTRATION_REJECTED_EVENT,
    GENERATION_PROCESS_ACTION,
)


def _now() -> datetime:
    return datetime.now(UTC)


#: 生产路线类型 → 产物媒体类型。路线没有显式媒体约束（ADR-R47 解析顺序第 ③ 层
#: 当前为空），因此用路线类型作显式映射；未知类型一律拒绝，不落 image/png 默认。
_MEDIA_BY_ROUTE_TYPE = {
    "image": "image/png",
    "video": "video/mp4",
    "audio": "audio/wav",
}


def _media_type_for_route(route_type: str, route_ref: str) -> str:
    normalized = (route_type or "").strip().lower()
    media = _MEDIA_BY_ROUTE_TYPE.get(normalized)
    if media is None:
        raise DomainError(
            ErrorRegistry.VALIDATION_ERROR,
            detail=(
                f"spec-media-type-unsupported: 路线 {route_ref} 类型 {route_type!r} "
                "没有可确定的产物媒体类型"
            ),
        )
    return media


def _provider_for_model(model_adapter_ref: str) -> str:
    """从模型适配器引用取供应商前缀；无前缀时用平台网关自身标识。"""
    ref = (model_adapter_ref or "").strip()
    head = ref.replace(":", "/").split("/")[0].strip()
    if head and len(head) <= 64:
        return head
    return "afs-gateway"


class GenerationService:
    def __init__(
        self,
        repository: Any,
        outbox_writer: Any,
        *,
        allow_inline: bool = False,
    ) -> None:
        self._repository = repository
        self._outbox_writer = outbox_writer
        # 内联准入默认关闭：任何忘记传参的装配都得到 fail-closed 的行为。
        # 把它做成构造期策略而不是调用期参数，是因为「谁能开这个口子」必须在
        # 装配点决定一次，而不是散落在每个请求里各表一次态。
        self._allow_inline = allow_inline

    async def request_generation(
        self,
        *,
        project_id: str,
        shot_id: str,
        shot_revision_id: str,
        production_route_ref: str,
        model_adapter_ref: str,
        constraint_snapshot_id: str,
        budget_ref: str,
        prompt_ref: str = "",
        created_by: str,
        tenant_id: UUID,
        generation_task_id: str = "",
        organization_id: UUID | None = None,
        shot_spec_id: str = "",
        negative_prompt: str | None = None,
        generation_parameters: dict[str, Any] | None = None,
    ) -> GenerationTask:
        """创建生成任务，一律停在 REQUESTED，等 Worker 持租约领取。

        请求方不能声明执行结果
        ----------------------
        这里曾经接受 ``result`` 参数且默认 ``SUCCEEDED``：调用方不传就算成功，
        既没有真实产物也没有执行证据，却能把任务推进到终态。执行成功是执行事实，
        只能由持有租约的执行器经 ``claim`` / ``finish`` 提交——成功必须绑定真实
        产物版本与质量档案版本。

        创建不是状态迁移
        ----------------
        ``GenerationTask`` 的初始态就是 REQUESTED，创建没有 ``from_status``。
        ``advance_status`` 要求真实的状态边（同态会被生命周期守卫拒绝，事实表
        也会因 ``ck_status_transition_advances`` 违约），所以这里用 ``record``
        只登记事件：审计看得到「有人请求了生成」，事实表却不该凭空造一条迁移。

        质量策略冻结（ADR-R42 C4）
        --------------------------
        任务创建时按 ``production_route_ref`` 读取已 VERIFIED 的路线，核对它确实
        属于同一 project / shot / tenant，再从路线取出权威质量策略冻结进任务。
        此后 T1/T2/T3 与 QC 只读任务冻结值，绝不重新解析「当前版本」——路线可
        被撤销、契约可演进，但一个已受理的任务对自己受理时的质量口径负责。

        仓储方法在归属不符或路线已撤销时返回 None，这里统一转成 NOT_FOUND：
        不区分「路线不存在」与「路线不属于你」，避免泄露他人路线是否存在。

        组织归属是事实而不是推断
        ------------------------
        ``organization_id`` 只来自验签 Principal，随任务行落库。下游 QC 的
        Worker / 调度器都没有 Principal，又受组织面 RLS 约束，必须能从一个
        已提交的数据行读到组织，才能建立组织上下文。任何时刻都不允许下游
        「猜」组织（比如按项目现查）——那会把「查不到」与「不属于任何组织」
        混成同一件事。
        """
        route = await self._repository.get_route_by_ref(
            production_route_ref,
            project_id=project_id,
            shot_id=shot_id,
            tenant_id=tenant_id,
        )
        if route is None:
            raise DomainError(
                ErrorRegistry.NOT_FOUND,
                detail=(
                    f"生成任务引用的生产路线不可用（route={production_route_ref}）："
                    "须为同一项目/镜头/租户下已 VERIFIED 的路线"
                ),
            )
        frozen_quality_profile = require_quality_profile(route.quality_profile_version)

        # 输入来源二选一（ADR-R47 §3）：生产路径不自报 prompt_ref，规格在此派生；
        # 内联路径只服务 E2E/本地联调，必须显式 ``inline:`` 且不得携带规格引用。
        ref = (prompt_ref or "").strip()
        spec: GenerationSpec | None = None
        if ref:
            # 先判准入再判形态：两个分支都发生在任何写入之前，但语义不同——
            # 「这个部署根本不允许自报提示词」与「自报的形态不对」不能混成一句。
            if not self._allow_inline:
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail=(
                        f"inline-generation-disabled: prompt_ref={ref[:40]!r} 是调用方"
                        "自报提示词，会绕过 ShotSpec→GenerationSpec 派生与冻结校验；"
                        "生产任务必须省略 prompt_ref 由系统派生"
                    ),
                )
            if not ref.startswith("inline:"):
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail=(
                        f"prompt_ref={ref!r} 不是可自报的形态：生产任务必须省略 prompt_ref "
                        "由系统派生 GenerationSpec，只有 E2E 允许 inline:<正文>"
                    ),
                )
            if shot_spec_id:
                raise DomainError(
                    ErrorRegistry.VALIDATION_ERROR,
                    detail="内联任务不得同时声明 shot_spec_id（输入来源互斥）",
                )
        else:
            spec = await self._derive_spec(
                route=route,
                project_id=project_id,
                shot_revision_id=shot_revision_id,
                shot_spec_id=shot_spec_id,
                production_route_ref=production_route_ref,
                constraint_snapshot_id=constraint_snapshot_id,
                model_adapter_ref=model_adapter_ref,
                negative_prompt=negative_prompt,
                generation_parameters=generation_parameters,
                created_by=created_by,
                tenant_id=tenant_id,
            )
            ref = f"genspec:{spec.generation_spec_id}"

        # 幂等键 = (tenant_id, generation_task_id)（S-4）：同键同输入返回既有任务，
        # 同键不同输入一律 409——不能靠「再插一条同名任务」把两份输入都变成事实。
        if generation_task_id.strip():
            existing: GenerationTask | None = await self._repository.get_task_by_business_id(
                generation_task_id, tenant_id=tenant_id
            )
            if existing is not None:
                if await self._same_request(
                    existing,
                    project_id=project_id,
                    shot_id=shot_id,
                    shot_revision_id=shot_revision_id,
                    production_route_ref=production_route_ref,
                    model_adapter_ref=model_adapter_ref,
                    constraint_snapshot_id=constraint_snapshot_id,
                    budget_ref=budget_ref,
                    prompt_ref=ref,
                    spec=spec,
                ):
                    return existing
                raise DomainError(
                    ErrorRegistry.IDEMPOTENCY_CONFLICT,
                    detail=(
                        f"generation_task_id={generation_task_id} 已存在且输入不同："
                        "幂等键相同但内容不同，拒绝静默覆盖"
                    ),
                )

        if spec is not None:
            # 规格先落（同事务）：任务行的复合外键要求它已存在；内容相同的重复
            # 派生按唯一约束复用，不做「先删后插」。
            spec, _ = await self._repository.add_spec_reusing(spec)

        task = GenerationTask(
            entity_id=str(uuid4()),
            created_by=created_by,
            tenant_id=tenant_id,
            generation_task_id=generation_task_id,
            project_id=project_id,
            shot_id=shot_id,
            shot_revision_id=shot_revision_id,
            production_route_ref=production_route_ref,
            model_adapter_ref=model_adapter_ref,
            constraint_snapshot_id=constraint_snapshot_id,
            budget_ref=budget_ref,
            prompt_ref=ref,
            generation_spec_id=spec.generation_spec_id if spec is not None else None,
            quality_profile_version=frozen_quality_profile,
            organization_id=organization_id,
        )
        await self._repository.add(task)
        self._outbox_writer.record(
            aggregate_type="GenerationTask",
            aggregate_id=task.entity_id,
            tenant_id=tenant_id,
            event_type="GENERATION_REQUESTED",
            payload={
                "generation_task_id": task.generation_task_id,
                "project_id": task.project_id,
                "shot_id": task.shot_id,
                "shot_revision_id": task.shot_revision_id,
                "model_adapter_ref": task.model_adapter_ref,
                "created_by": created_by,
                "tenant_id": str(tenant_id),
            },
        )
        return task

    async def _derive_spec(
        self,
        *,
        route: Any,
        project_id: str,
        shot_revision_id: str,
        shot_spec_id: str,
        production_route_ref: str,
        constraint_snapshot_id: str,
        model_adapter_ref: str,
        negative_prompt: str | None,
        generation_parameters: dict[str, Any] | None,
        created_by: str,
        tenant_id: UUID,
    ) -> GenerationSpec:
        """读取 LOCKED ShotSpec 并派生规格；所有拒绝都在这里给出可区分文案。"""
        facts = await self._repository.get_shot_spec_for_revision(
            project_id=project_id,
            shot_revision_id=shot_revision_id,
            tenant_id=tenant_id,
            shot_spec_id=shot_spec_id,
        )
        if facts is None:
            raise DomainError(
                ErrorRegistry.NOT_FOUND,
                detail=(
                    f"spec-missing: 修订 {shot_revision_id} 没有可用规格"
                    f"（shot_spec_id={shot_spec_id or '<未指定>'}）"
                ),
            )
        if facts.status != "LOCKED":  # 契约 SHOTSPEC.LOCK：只读端口返回状态值，不 import 项目域枚举
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=(
                    f"spec-shot-spec-unlocked: 规格 {facts.entity_id} 当前为 {facts.status}，"
                    "只有 LOCKED 规格可以派生生成输入（DRAFT 试生成不在本阶段支持）"
                ),
            )
        if facts.shot_revision_id != shot_revision_id or facts.project_id != project_id:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail="spec-shot-spec-mismatch: 规格绑定的项目/修订与任务不一致",
            )
        media_type = _media_type_for_route(getattr(route, "route_type", ""), production_route_ref)
        provider = _provider_for_model(model_adapter_ref)
        return derive_spec(
            shot_spec=facts,
            tenant_id=tenant_id,
            created_by=created_by,
            project_id=project_id,
            production_route_ref=production_route_ref,
            constraint_snapshot_id=constraint_snapshot_id,
            model_adapter_ref=model_adapter_ref,
            provider=provider,
            media_type=media_type,
            negative_prompt=negative_prompt,
            generation_parameters=generation_parameters,
        )

    async def _same_request(
        self,
        existing: GenerationTask,
        *,
        project_id: str,
        shot_id: str,
        shot_revision_id: str,
        production_route_ref: str,
        model_adapter_ref: str,
        constraint_snapshot_id: str,
        budget_ref: str,
        prompt_ref: str,
        spec: GenerationSpec | None,
    ) -> bool:
        """幂等键命中的旧任务是否由**同一份输入**产生（逐字段比对）。"""
        if (
            existing.project_id != project_id
            or existing.shot_id != shot_id
            or existing.shot_revision_id != shot_revision_id
            or existing.production_route_ref != production_route_ref
            or existing.model_adapter_ref != model_adapter_ref
            or existing.constraint_snapshot_id != constraint_snapshot_id
            or existing.budget_ref != budget_ref
            or existing.prompt_ref != prompt_ref
        ):
            return False
        if spec is None:
            return existing.generation_spec_id is None
        if existing.generation_spec_id != spec.generation_spec_id:
            return False
        stored: GenerationSpec | None = await self._repository.get_spec(spec.generation_spec_id)
        if stored is None:
            return False
        # 内容版本不同即不同规格：旧版本可能对同一字段有另一种解释，按「同输入」
        # 复用会让任务执行一份自己没派生过的结构。
        if stored.spec_schema_version != spec.spec_schema_version:
            return False
        return stored.identity_payload() == spec.identity_payload()

    # ---- R42 T0/T1：写入意图与存储确认 ---------------------------------- #

    async def prepare_artifact(
        self,
        *,
        task_id: str,
        worker_id: str,
        locator: str,
        sha256: str,
        media_type: str,
        attempt_id: str,
    ) -> ArtifactManifest:
        """T0：落产物写入意图。此事务必须早于对象存储写入。

        ``media_type`` 必须与 ``locator`` 扩展名推导出的类型一致（双射），否则
        拒绝——落一条「定位符说 png、类型字段说 mp4」的意图，等于让恢复流程与
        T2 核验各自拿到互相矛盾的事实。
        """
        task = await self._load(task_id)
        task.require_lease_owner(worker_id)
        locator = validate_locator_or_raise(locator)
        parsed, problem = parse_locator(locator)
        if parsed is None:
            raise DomainError(ErrorRegistry.VALIDATION_ERROR, detail=problem)
        digest = sha256.strip().lower()
        if parsed.sha256.lower() != digest:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail="locator 内嵌摘要与产物 sha256 不一致，拒绝固化矛盾事实",
            )
        normalized_media = media_type.strip().lower()
        if parsed.media_type != normalized_media:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail=(
                    f"locator 推导的媒体类型 {parsed.media_type!r} 与申报的 "
                    f"{media_type!r} 不一致，拒绝固化矛盾事实"
                ),
            )
        manifest = ArtifactManifest(
            entity_id=str(uuid4()),
            created_by=worker_id,
            tenant_id=task.tenant_id,
            generation_task_id=task.generation_task_id,
            project_id=task.project_id,
            locator=locator,
            sha256=digest,
            media_type=normalized_media,
            attempt_id=attempt_id,
        )
        await self._repository.add_manifest(manifest)
        return manifest

    async def list_pending_artifacts(self, *, task_id: str) -> list[ArtifactManifest]:
        """PR-G：任务当前所有未确认（PREPARED）的产物意图，按创建序稳定返回。

        Worker 恢复入口只读调用：先看历史意图能否直接续上，再决定是否重新调模型。
        """
        task = await self._load(task_id)
        return cast(
            list[ArtifactManifest],
            await self._repository.list_pending_prepared(task.generation_task_id),
        )

    async def abandon_artifact(
        self,
        *,
        task_id: str,
        worker_id: str,
        attempt_id: str,
        reason: str,
    ) -> ArtifactManifest:
        """PR-G：放弃未确认的产物意图（对象确定不存在或内容不可复用，将被新 attempt 取代）。

        只有持有有效租约的 Worker 能放弃（``require_lease_owner`` 同时校验归属与
        到期），只有 PREPARED 可放弃（状态机保证）。放弃不删除行——它保留
        「我们曾尝试把这份内容落成这个定位符」的事实，供审计与孤儿对象对账。
        """
        task = await self._load(task_id)
        task.require_lease_owner(worker_id)
        manifest = await self._repository.get_manifest_by_task_attempt(
            task.generation_task_id, attempt_id
        )
        if manifest is None:
            raise DomainError(
                ErrorRegistry.NOT_FOUND,
                detail=(
                    f"产物写入意图不存在（task={task.generation_task_id}, attempt={attempt_id}）"
                ),
            )
        manifest = cast(ArtifactManifest, manifest)
        expected_version = manifest.entity_version
        await self._repository.save_manifest(
            manifest.abandon(f"t1-abandon:{reason}:{uuid4()}"), expected_version
        )
        return manifest

    async def confirm_artifact(
        self,
        *,
        task_id: str,
        worker_id: str,
        attempt_id: str,
        locator: str,
        sha256: str,
        media_type: str,
    ) -> GenerationTask:
        """T1：确认对象已落盘，推 AWAITING 并把登记请求写入同一事务的 outbox。"""
        task = await self._load(task_id)
        task.require_lease_owner(worker_id)
        manifest = await self._repository.get_manifest_by_task_attempt(
            task.generation_task_id, attempt_id
        )
        if manifest is None:
            raise DomainError(
                ErrorRegistry.NOT_FOUND,
                detail=f"产物写入意图不存在（task={task.generation_task_id}, attempt={attempt_id}）",
            )
        if manifest.status is not ArtifactManifestStatus.PREPARED:
            raise DomainError(
                ErrorRegistry.STATE_TRANSITION_DENIED,
                detail=f"产物意图当前为 {manifest.status.value}，不能重复确认",
            )
        if (
            manifest.locator != locator
            or manifest.sha256 != sha256.strip().lower()
            or manifest.media_type != media_type.strip().lower()
        ):
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail="落盘产物的 locator/sha256/media_type 与 T0 意图不一致，禁止登记",
            )
        if not task.quality_profile_version.strip():
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail="质量策略未冻结：任务缺少 quality_profile_version",
            )

        expected_version = manifest.entity_version
        await self._repository.save_manifest(
            manifest.mark_stored(f"t1-store:{uuid4()}"), expected_version
        )
        await advance_status(
            task,
            GenerationTaskStatus.AWAITING_ASSET_REGISTRATION,
            repository=self._repository,
            outbox_writer=self._outbox_writer,
            aggregate_type="GenerationTask",
            event_type="ASSET_REGISTRATION_REQUESTED",
            tenant_id=task.tenant_id,
            payload=stamp_event_payload(
                {
                    "generation_task_id": task.generation_task_id,
                    "project_id": task.project_id,
                    "tenant_id": str(task.tenant_id),
                    "locator": manifest.locator,
                    "sha256": manifest.sha256,
                    "attempt_id": manifest.attempt_id,
                    "media_type": media_type,
                    "quality_profile_version": task.quality_profile_version,
                    "worker_id": worker_id,
                }
            ),
            resource_type="GenerationTask",
            owner_action=GENERATION_PROCESS_ACTION,
            conflict_detail="任务已进入等待登记态，请勿重复确认",
            domain_operation=lambda audit_ref, action: task.await_asset_registration(
                worker_id, audit_ref, action
            ),
        )
        return task

    # ---- Phase 2：异步租约（GENERATION.PROCESS）-------------------------- #

    async def _load(self, task_id: str) -> GenerationTask:
        task = await self._repository.get_by_id(task_id)
        if task is None:
            raise DomainError(ErrorRegistry.NOT_FOUND, detail=f"生成任务不存在: {task_id}")
        return cast(GenerationTask, task)

    async def claim(
        self,
        *,
        task_id: str,
        worker_id: str,
        lease_seconds: int,
    ) -> GenerationTask:
        """REQUESTED → RUNNING：领取租约。"""
        task = await self._load(task_id)
        expires = _now() + timedelta(seconds=lease_seconds)
        await advance_status(
            task,
            GenerationTaskStatus.RUNNING,
            repository=self._repository,
            outbox_writer=self._outbox_writer,
            aggregate_type="GenerationTask",
            event_type="GENERATION_STARTED",
            tenant_id=task.tenant_id,
            payload={
                "generation_task_id": task.generation_task_id,
                "worker_id": worker_id,
                "lease_expires_at": expires.isoformat(),
                "attempt_count": task.attempt_count + 1,
            },
            resource_type="GenerationTask",
            owner_action=GENERATION_PROCESS_ACTION,
            conflict_detail="任务已被其他 Worker 领取，请勿重复领取",
            actor_field="worker_id",
            actor=worker_id,
            domain_operation=lambda audit_ref, action: task.claim(worker_id, expires, audit_ref),
        )
        return task

    async def renew(
        self,
        *,
        task_id: str,
        worker_id: str,
        lease_seconds: int,
    ) -> GenerationTask:
        """心跳续租：不迁移状态，只前移到期时间。"""
        task = await self._load(task_id)
        task.require_lease_owner(worker_id)
        expires = _now() + timedelta(seconds=lease_seconds)
        await save_versioned_entity(
            task,
            mutation=lambda audit_ref, action: task.renew(worker_id, expires, audit_ref),
            audit_ref=f"lease-renew:{uuid4()}",
            repository=self._repository,
            outbox_writer=self._outbox_writer,
            aggregate_type="GenerationTask",
            aggregate_id=task.entity_id,
            event_type="GENERATION_LEASE_RENEWED",
            tenant_id=task.tenant_id,
            payload={
                "generation_task_id": task.generation_task_id,
                "worker_id": worker_id,
                "lease_expires_at": expires.isoformat(),
                "attempt_count": task.attempt_count,
            },
            owner_action=GENERATION_PROCESS_ACTION,
            conflict_detail="租约续期并发冲突，请重试",
        )
        return task

    async def finish(
        self,
        *,
        task_id: str,
        worker_id: str,
        result: Literal["FAILED"],
        evidence_ref: str = "",
    ) -> GenerationTask:
        """RUNNING → FAILED：只有租约持有者能登记失败。

        成功终态不属于这里：ADR-R42 C1/C3 要求它只能由资产域登记回执驱动的
        T3 推进。这里若仍接受 ``SUCCEEDED``，Worker 就保有自报资产已登记的路径，
        而 QC 与对账拿到的将是一个没有资产事实支撑的成功标记。
        """
        if result != "FAILED":
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail="成功终态必须由登记回执（T3）推进，不能由 Worker 自报",
            )
        task = await self._load(task_id)
        task.require_lease_owner(worker_id)
        target = GenerationTaskStatus.FAILED
        payload = {
            "generation_task_id": task.generation_task_id,
            "worker_id": worker_id,
            "evidence_ref": evidence_ref,
            "attempt_count": task.attempt_count,
        }
        await advance_status(
            task,
            target,
            repository=self._repository,
            outbox_writer=self._outbox_writer,
            aggregate_type="GenerationTask",
            event_type="GENERATION_FAILED",
            tenant_id=task.tenant_id,
            payload=payload,
            resource_type="GenerationTask",
            owner_action=GENERATION_PROCESS_ACTION,
            conflict_detail="任务终结并发冲突，请重试",
        )
        return task

    async def complete_from_receipt(
        self,
        *,
        generation_task_id: str,
        asset_version_id: str,
        reason: str = "",
    ) -> GenerationTask:
        """T3：以登记回执为唯一凭据推进终态（成功事件由这里发出）。"""
        task = await self._repository.get_by_generation_task_id(generation_task_id)
        if task is None:
            raise DomainError(
                ErrorRegistry.NOT_FOUND,
                detail=f"生成任务不存在: {generation_task_id}",
            )
        task = cast(GenerationTask, task)
        quality_profile_version = task.quality_profile_version
        if task.status in (
            GenerationTaskStatus.SUCCEEDED,
            GenerationTaskStatus.FAILED,
        ):
            # at-least-once 投递的重复消费：终态已由首次消费落库，幂等返回。
            return task
        payload = stamp_event_payload(
            {
                "generation_task_id": task.generation_task_id,
                "worker_id": "svc:asset-registration",
                "evidence_ref": reason or "asset-registration-receipt",
                "attempt_count": task.attempt_count,
                "project_id": task.project_id,
                "shot_id": task.shot_id,
            }
        )
        if asset_version_id:
            await advance_status(
                task,
                GenerationTaskStatus.SUCCEEDED,
                repository=self._repository,
                outbox_writer=self._outbox_writer,
                aggregate_type="GenerationTask",
                event_type="GENERATION_SUCCEEDED",
                tenant_id=task.tenant_id,
                payload={
                    **payload,
                    "asset_version_id": asset_version_id,
                    "quality_profile_version": quality_profile_version,
                },
                resource_type="GenerationTask",
                owner_action=ASSET_REGISTRATION_COMPLETED_EVENT,
                conflict_detail="任务已由其他回执推进，请重新读取终态",
                domain_operation=lambda audit_ref, action: task.bind_registration_result(
                    asset_version_id,
                    quality_profile_version,
                    audit_ref,
                    action,
                    GenerationTaskStatus.SUCCEEDED,
                ),
            )
        else:
            await advance_status(
                task,
                GenerationTaskStatus.FAILED,
                repository=self._repository,
                outbox_writer=self._outbox_writer,
                aggregate_type="GenerationTask",
                event_type="GENERATION_FAILED",
                tenant_id=task.tenant_id,
                payload=payload,
                resource_type="GenerationTask",
                owner_action=ASSET_REGISTRATION_REJECTED_EVENT,
                conflict_detail="任务已由其他回执推进，请重新读取终态",
                domain_operation=lambda audit_ref, action: task.reject_from_registration(
                    audit_ref, action
                ),
            )
        return task

    async def release_expired(self, *, task_id: str) -> GenerationTask:
        """RUNNING → REQUESTED：租约到期回收，任务可被重新领取。

        由扫尾进程调用：判据是 ``lease_expires_at``，与谁持有无关。
        """
        task = await self._load(task_id)
        await advance_status(
            task,
            GenerationTaskStatus.REQUESTED,
            repository=self._repository,
            outbox_writer=self._outbox_writer,
            aggregate_type="GenerationTask",
            event_type="GENERATION_LEASE_EXPIRED",
            tenant_id=task.tenant_id,
            payload={
                "generation_task_id": task.generation_task_id,
                "worker_id": task.lease_owner,
                "attempt_count": task.attempt_count,
            },
            resource_type="GenerationTask",
            owner_action=GENERATION_PROCESS_ACTION,
            conflict_detail="租约回收并发冲突，请重试",
            domain_operation=lambda audit_ref, action: task.release_expired(_now(), audit_ref),
        )
        return task


__all__ = ["GenerationService"]
