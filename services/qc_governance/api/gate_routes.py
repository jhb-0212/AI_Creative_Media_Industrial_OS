"""Gate 决策 API 路由（薄层，R16-D3）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from packages.shared.outbox_writer import SqlAlchemyOutboxWriter
from packages.shared.unit_of_work import UnitOfWork
from services.identity_access.deps import (
    Principal,
    authorize_on_parent,
    get_qc_governance_tenant_uow,
    get_read_qc_governance_tenant_uow,
    require_role,
)
from services.qc_governance.repository.sqlalchemy_repo import (
    SqlAlchemyGateDecisionRepository,
)
from services.qc_governance.service.gate_readiness import GateReadinessService
from services.qc_governance.service.gate_service import GateService

router = APIRouter(prefix="/gate-decisions", tags=["gate-decision"])


def _service(session: AsyncSession) -> GateService:
    return GateService(
        SqlAlchemyGateDecisionRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def _get_service(uow: UnitOfWork = Depends(get_qc_governance_tenant_uow)) -> GateService:
    return _service(uow.session)


def _get_readiness_service(
    uow: UnitOfWork = Depends(get_read_qc_governance_tenant_uow),
) -> GateReadinessService:
    return GateReadinessService(SqlAlchemyGateDecisionRepository(uow.session))


class ApproveGateRequest(BaseModel):
    """记录一次 Gate 决策（APPROVED / REJECTED）。"""

    gate_key: str = Field(..., min_length=1, max_length=64)
    project_id: str = Field(..., min_length=1, max_length=64)
    decision: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    gate_instance_id: str = Field("", max_length=64)
    constraint_snapshot_id: str = Field("", max_length=128)
    entry_criteria: str = Field("", max_length=500)
    reason_code: str = Field("", max_length=64)
    comment: str = Field("", max_length=500)
    required_artifacts: str = Field("", max_length=500)
    evidence_refs: list[str] = Field(default_factory=list)
    reviewers: list[str] = Field(default_factory=list)
    ruleset_version: int = Field(1, ge=1)
    scope: dict[str, Any] = Field(default_factory=dict)


@router.post("", status_code=201)
async def approve_gate(
    body: ApproveGateRequest,
    principal: Principal = Depends(require_role("PRODUCTION.GATE.APPROVE")),
    uow: UnitOfWork = Depends(get_qc_governance_tenant_uow),
    service: GateService = Depends(_get_service),
) -> dict[str, Any]:
    """记录一次 Gate 决策。

    「角色分离」= 授权角色分离 + 身份服务端派生：`decided_by` 只取验签后的
    `principal.subject_id`，请求体没有该字段；Agent/非授权角色在 `require_role`
    处直接 403。Gate 没有申请人，故不做「申请人 ≠ 批准人」的主体比对——那是
    剧本/预算/拆镜草案等有申请人的动作的职责。

    决策与它的审批事件同处一个事务：任一侧失败都整体回滚，不留下「有事件、
    无记录」的形态（那正是此前内存仓储的失效模式）。
    """
    await authorize_on_parent(
        "PRODUCTION.GATE.APPROVE",
        principal,
        uow.session,
        parent_type="Project",
        parent_id=body.project_id,
    )
    record = await service.approve_gate(
        gate_key=body.gate_key,
        project_id=body.project_id,
        decision=body.decision,
        decided_by=principal.subject_id,
        tenant_id=principal.tenant_id,
        gate_instance_id=body.gate_instance_id,
        constraint_snapshot_id=body.constraint_snapshot_id,
        entry_criteria=body.entry_criteria,
        reason_code=body.reason_code,
        comment=body.comment,
        required_artifacts=body.required_artifacts,
        evidence_refs=body.evidence_refs,
        reviewers=body.reviewers,
        ruleset_version=body.ruleset_version,
        scope=body.scope,
    )
    await uow.commit()
    return record.to_dict()


@router.get("/readiness")
async def gate_readiness(
    project_id: str = Query(..., min_length=1, max_length=64),
    profile: str = Query("DELIVERY", min_length=1, max_length=64),
    principal: Principal = Depends(require_role("PRODUCTION.GATE.APPROVE")),
    service: GateReadinessService = Depends(_get_readiness_service),
) -> dict[str, Any]:
    """发布准入只读判定：只投影已落库的 GateDecision，不写任何表。

    Gate 当前状态不是可变实例表，而是同一 project + gate_key 下最新决策的
    投影。``ready=false`` 时 `blocking_gate_keys` 列出全部未满足项（缺失的
    记为 PENDING、被拒的记为 REJECTED）。真正的交付发布入口尚未实现；本端点
    只提供可验证的准入结论，不把「能查询」当成「已经在拦截发布」。
    """
    readiness = await service.evaluate(project_id=project_id, profile=profile)
    return readiness.to_dict()


__all__ = ["router"]
