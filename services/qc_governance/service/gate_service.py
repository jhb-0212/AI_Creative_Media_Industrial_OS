"""Gate 应用服务（Gate 决策记录，R16-D3）。

「角色分离」的运行时语义（F8 收口，避免契约写了而代码没有可验证答案）
------------------------------------------------------------------
`PRODUCTION.GATE.APPROVE` 的 `approval_requirement` 写的是「强制角色分离、
证据与审批记录」。本动作**没有申请人字段**，因此这里的角色分离指：

1. **授权角色分离**：token 主体必须落在 `allowed_principals` 内，由
   `require_role` 在进入本服务之前拒绝（负向用例 ACT-GATE-NEG-001）；
2. **身份不可自报**：`decided_by` 由路由从验签后的 `Principal.subject_id`
   写入，请求体没有这个字段——伪造 body 不能改变审批主体；
3. **Agent 不得代批**：Agent 主体不在 Gate 授权人集合内（授权矩阵约束）。

不把「申请人 ≠ 批准人」硬套到 Gate：Gate 是阶段门评审，不是「提交-批准」
两步流；把它伪装成有申请人的流程会引入一个没有数据来源的字段。需要主体级
分离的是 `SCRIPT.LOCK.APPROVE` / `BUDGET.SHOT.APPROVE` / `SHOT.DRAFT.CONFIRM`
这类有明确申请人的动作，它们各自在领域层比对主体。
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from services.qc_governance.domain.gate_decision import GateDecision


class GateService:
    def __init__(self, repository: Any, outbox_writer: Any) -> None:
        self._repository = repository
        self._outbox_writer = outbox_writer

    async def approve_gate(
        self,
        *,
        gate_key: str,
        project_id: str,
        decision: str,
        decided_by: str,
        tenant_id: UUID,
        gate_instance_id: str = "",
        constraint_snapshot_id: str = "",
        entry_criteria: str = "",
        reason_code: str = "",
        comment: str = "",
        required_artifacts: str = "",
        evidence_refs: list[str] | None = None,
        reviewers: list[str] | None = None,
        ruleset_version: int = 1,
        scope: dict[str, Any] | None = None,
    ) -> GateDecision:
        record = GateDecision(
            entity_id=str(uuid4()),
            created_by=decided_by,
            tenant_id=tenant_id,
            gate_key=gate_key,
            project_id=project_id,
            decision=decision,
            decided_by=decided_by,
            gate_instance_id=gate_instance_id,
            constraint_snapshot_id=constraint_snapshot_id,
            entry_criteria=entry_criteria,
            reason_code=reason_code,
            comment=comment,
            required_artifacts=required_artifacts,
            evidence_refs=evidence_refs or [],
            reviewers=reviewers or [],
            ruleset_version=ruleset_version,
            scope=scope or {},
        )
        await self._repository.add(record)
        self._outbox_writer.record(
            aggregate_type="GateDecision",
            aggregate_id=record.entity_id,
            tenant_id=tenant_id,
            event_type="PRODUCTION_GATE_APPROVED",
            payload={
                "gate_key": record.gate_key,
                "project_id": record.project_id,
                "decision": record.decision,
                "decided_by": decided_by,
                "tenant_id": str(tenant_id),
            },
        )
        return record


__all__ = ["GateService"]
