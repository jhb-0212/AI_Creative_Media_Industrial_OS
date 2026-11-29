"""生成预算准入的单元测试（ADR-R49 §3）。

覆盖三层：
- `budget_ref` 格式：只接受 ``shot-budget:<request_id>``，裸 id / 其它前缀拒绝；
- 资格判定：未批准、跨项目/镜头、无 RESERVE 流水分别拒绝，合格才返回流水 id；
- 装配键：生产路由使用的字面量必须与组合根登记的常量一致。
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from packages.errors.error_codes import DomainError
from services.budget_quota.domain.enums import ShotBudgetRequestStatus
from services.budget_quota.repository.generation_budget_guard import (
    assert_reservation_eligible,
    parse_budget_ref,
)
from services.production_planning.api.generation_routes import (
    _BUDGET_GUARD_FACTORY_KEY,
    RequestGenerationRequest,
)

_TENANT = uuid4()


def _request(*, status: ShotBudgetRequestStatus, project: str = "proj-1", shot: str = "shot-1"):
    return SimpleNamespace(
        request_id="req-1",
        entity_id="req-entity-1",
        status=status,
        project_id=project,
        shot_id=shot,
    )


def test_parse_budget_ref_accepts_only_prefixed_request_id() -> None:
    assert parse_budget_ref("shot-budget:REQ-001") == "REQ-001"
    for bad in ("REQ-001", "budget:REQ-001", "shot-budget:", "shot-budget:   "):
        with pytest.raises(DomainError):
            parse_budget_ref(bad)


def test_eligible_requires_approved_status() -> None:
    with pytest.raises(DomainError) as caught:
        assert_reservation_eligible(
            request=_request(status=ShotBudgetRequestStatus.DRAFT),
            reservation=SimpleNamespace(entity_id="ledger-1"),
            project_id="proj-1",
            shot_id="shot-1",
        )
    assert "APPROVED" in str(caught.value)


def test_eligible_rejects_cross_project_or_shot() -> None:
    with pytest.raises(DomainError) as caught:
        assert_reservation_eligible(
            request=_request(
                status=ShotBudgetRequestStatus.APPROVED, project="proj-2", shot="shot-1"
            ),
            reservation=SimpleNamespace(entity_id="ledger-1"),
            project_id="proj-1",
            shot_id="shot-1",
        )
    assert "不一致" in str(caught.value)


def test_eligible_requires_reserve_ledger() -> None:
    with pytest.raises(DomainError) as caught:
        assert_reservation_eligible(
            request=_request(status=ShotBudgetRequestStatus.APPROVED),
            reservation=None,
            project_id="proj-1",
            shot_id="shot-1",
        )
    assert "RESERVE" in str(caught.value)


def test_eligible_returns_reservation_id() -> None:
    ledger_id = assert_reservation_eligible(
        request=_request(status=ShotBudgetRequestStatus.APPROVED),
        reservation=SimpleNamespace(entity_id="ledger-1"),
        project_id="proj-1",
        shot_id="shot-1",
    )
    assert ledger_id == "ledger-1"


def test_request_model_rejects_free_form_budget_ref() -> None:
    payload = {
        "project_id": "proj-1",
        "shot_id": "shot-1",
        "shot_revision_id": "rev-1",
        "production_route_ref": "route-1",
        "model_adapter_ref": "adapter-1",
        "constraint_snapshot_id": "snap-1",
        "budget_ref": "budget-1",
    }
    with pytest.raises(ValidationError):
        RequestGenerationRequest(**payload)
    assert RequestGenerationRequest(**{**payload, "budget_ref": "shot-budget:REQ-1"}).budget_ref


def test_route_guard_key_matches_combination_root() -> None:
    """使用点字面量必须与 apps/api/wiring.py 的常量一致（R1 禁止反向 import）。"""
    from apps.api.wiring import BUDGET_RESERVATION_GUARD_FACTORY

    assert _BUDGET_GUARD_FACTORY_KEY == BUDGET_RESERVATION_GUARD_FACTORY
