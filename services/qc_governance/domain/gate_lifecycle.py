"""GateInstance 的只读生命周期投影（ADR-R49 §2）。

为什么不是一张 ``gate_instances`` 表
------------------------------------
``GateDecision`` 是不可变证据：一次审批一条记录，撤销只能记新决策，不能改历史。
如果再建一张可变的 ``GateInstance`` 表，就必须回答「实例状态和最新决策不一致时
谁对」——这是第二份事实源，迟早会漂移。

因此 Gate 的当前状态是**投影**：对同一 ``(project_id, gate_key)`` 取
``decided_at`` 最新的决策；没有决策就是 ``PENDING``。历史条数保留在
``history_count``，能看出「重新裁决过几次」，但不会让旧结论覆盖新结论。

发布准入（release readiness）也建立在这个投影上：一个 profile 的全部必需
gate 都必须是最新 APPROVED，否则 ``BLOCKED``。真正的发布动作（交付 Manifest）
尚未实现，但准入判定已经是可调用、可测试的，不再是一句注释。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from packages.errors.error_codes import DomainError, ErrorRegistry
from services.qc_governance.domain.gate_decision import GateDecision

GateLifecycleStatus = Literal["PENDING", "APPROVED", "REJECTED"]


@dataclass(frozen=True)
class GateLifecycle:
    """一个 Gate 的当前投影（不可变快照，不持有数据库会话）。"""

    gate_key: str
    status: GateLifecycleStatus
    decided_at: str = ""
    decided_by: str = ""
    decision_id: str = ""
    reason_code: str = ""
    evidence_refs: tuple[str, ...] = ()
    history_count: int = 0

    @property
    def approved(self) -> bool:
        return self.status == "APPROVED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_key": self.gate_key,
            "status": self.status,
            "decided_at": self.decided_at,
            "decided_by": self.decided_by,
            "decision_id": self.decision_id,
            "reason_code": self.reason_code,
            "evidence_refs": list(self.evidence_refs),
            "history_count": self.history_count,
        }


def project_gate(
    gate_key: str, decisions: list[GateDecision]
) -> GateLifecycle:
    """从**已按最新在前排序**的决策列表投影一个 Gate。

    调用方必须保证排序；这里不重排是有意的：排序是 SQL 的职责，领域层只做
    投影。若传入顺序错误，``history_count`` 仍对，但「最新」会错——因此仓储
    的排序子句与这里共用同一个契约（decided_at, created_at, entity_id）。
    """
    if not decisions:
        return GateLifecycle(gate_key=gate_key, status="PENDING")
    latest = decisions[0]
    if latest.gate_key != gate_key:
        raise DomainError(
            ErrorRegistry.INTERNAL_ERROR,
            detail=f"Gate 投影输入错配：期望 {gate_key!r}，实际 {latest.gate_key!r}",
        )
    return GateLifecycle(
        gate_key=gate_key,
        status="APPROVED" if latest.decision == "APPROVED" else "REJECTED",
        decided_at=latest.decided_at.isoformat(),
        decided_by=latest.decided_by,
        decision_id=latest.entity_id,
        reason_code=latest.reason_code,
        evidence_refs=tuple(latest.evidence_refs),
        history_count=len(decisions),
    )


__all__ = ["GateLifecycle", "GateLifecycleStatus", "project_gate"]
