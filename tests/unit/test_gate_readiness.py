"""Gate 生命周期投影与发布准入的单元测试（ADR-R49 §2）。

钉住四件事：
- 没有决策 = PENDING，不是「默认通过」；
- 同一 gate 多次决策时，最新一条决定当前状态，历史条数仍可见；
- profile 必需 gate 缺失或被拒 = BLOCKED，且列出全部阻塞项；
- 未知 profile fail-closed，不回落到默认清单。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from packages.errors.error_codes import DomainError
from services.qc_governance.domain.gate_decision import GateDecision
from services.qc_governance.domain.gate_lifecycle import project_gate
from services.qc_governance.service.gate_readiness import GateReadinessService

_TENANT = uuid4()
_NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def _decision(
    *,
    gate_key: str,
    decision: str,
    minutes: int,
    entity_id: str | None = None,
    reason_code: str = "",
) -> GateDecision:
    return GateDecision(
        entity_id=entity_id or f"gd-{gate_key}-{minutes}",
        created_by="director",
        tenant_id=_TENANT,
        gate_key=gate_key,
        project_id="proj-1",
        decision=decision,
        decided_by="director",
        decided_at=_NOW + timedelta(minutes=minutes),
        reason_code=reason_code,
    )


class _FakeGateRepo:
    def __init__(self, rows: list[GateDecision]) -> None:
        # 仓储契约：最新在前。测试数据显式按 decided_at 倒序，模拟 SQL 排序。
        self._rows = sorted(rows, key=lambda row: row.decided_at, reverse=True)

    async def list_by_project(
        self, project_id: str, *, gate_key: str | None = None
    ) -> list[GateDecision]:
        return [
            row
            for row in self._rows
            if row.project_id == project_id and (gate_key is None or row.gate_key == gate_key)
        ]


def test_project_gate_pending_when_no_decision() -> None:
    lifecycle = project_gate("GATE4", [])
    assert lifecycle.status == "PENDING"
    assert lifecycle.approved is False
    assert lifecycle.history_count == 0


def test_project_gate_latest_decision_wins_and_history_counted() -> None:
    rows = [
        _decision(gate_key="GATE4", decision="REJECTED", minutes=0),
        _decision(gate_key="GATE4", decision="APPROVED", minutes=10),
    ]
    lifecycle = project_gate("GATE4", sorted(rows, key=lambda r: r.decided_at, reverse=True))
    assert lifecycle.status == "APPROVED"
    assert lifecycle.history_count == 2
    assert lifecycle.decision_id == "gd-GATE4-10"


def test_project_gate_rejects_mismatched_key() -> None:
    with pytest.raises(DomainError):
        project_gate("GATE4", [_decision(gate_key="GATE3", decision="APPROVED", minutes=0)])


async def test_readiness_blocks_on_missing_and_rejected_gates() -> None:
    rows = [
        _decision(gate_key="GATE4", decision="APPROVED", minutes=0),
        _decision(gate_key="PICTURE_LOCK", decision="REJECTED", minutes=5),
    ]
    service = GateReadinessService(
        _FakeGateRepo(rows),
        catalog={
            "DELIVERY": ("GATE4", "PICTURE_LOCK", "RIGHTS_EVIDENCE"),
            "INTERNAL": ("GATE4",),
        },
    )
    readiness = await service.evaluate("proj-1", "DELIVERY")
    assert readiness.ready is False
    assert readiness.blocking_gate_keys == ("PICTURE_LOCK", "RIGHTS_EVIDENCE")
    statuses = {gate.gate_key: gate.status for gate in readiness.gates}
    assert statuses == {
        "GATE4": "APPROVED",
        "PICTURE_LOCK": "REJECTED",
        "RIGHTS_EVIDENCE": "PENDING",
    }


async def test_readiness_ready_only_when_all_required_approved() -> None:
    rows = [
        _decision(gate_key="GATE4", decision="APPROVED", minutes=0),
    ]
    service = GateReadinessService(
        _FakeGateRepo(rows), catalog={"INTERNAL": ("GATE4",)}
    )
    readiness = await service.evaluate("proj-1", "INTERNAL")
    assert readiness.ready is True
    assert readiness.blocking_gate_keys == ()
    with pytest.raises(DomainError):
        await service.evaluate("proj-1", "NOT_REGISTERED")


async def test_assert_release_ready_lists_every_blocker() -> None:
    service = GateReadinessService(
        _FakeGateRepo([]),
        catalog={"DELIVERY": ("GATE4", "PICTURE_LOCK", "RIGHTS_EVIDENCE")},
    )
    with pytest.raises(DomainError) as caught:
        await service.assert_release_ready("proj-1", "DELIVERY")
    detail = str(caught.value)
    for key in ("GATE4", "PICTURE_LOCK", "RIGHTS_EVIDENCE"):
        assert key in detail
    assert "release-gate-blocked" in detail
