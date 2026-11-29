"""预算额度领域状态机（状态机跟对象走，F2 收口）。"""

from __future__ import annotations

from packages.shared.lifecycle import Lifecycle, Transition
from services.budget_quota.domain.enums import ShotBudgetRequestStatus

BUDGET_SHOT_APPROVE_ACTION = "BUDGET.SHOT.APPROVE"
SHOT_BUDGET_REQUEST_TRANSITIONS: tuple[Transition[ShotBudgetRequestStatus], ...] = (
    Transition(
        ShotBudgetRequestStatus.DRAFT,
        ShotBudgetRequestStatus.APPROVED,
        BUDGET_SHOT_APPROVE_ACTION,
    ),
    Transition(
        ShotBudgetRequestStatus.DRAFT,
        ShotBudgetRequestStatus.REJECTED,
        BUDGET_SHOT_APPROVE_ACTION,
    ),
)

SHOT_BUDGET_REQUEST_LIFECYCLE = Lifecycle(
    object_name="ShotBudgetRequest",
    states=tuple(ShotBudgetRequestStatus),
    edges=SHOT_BUDGET_REQUEST_TRANSITIONS,
    initial_states=(ShotBudgetRequestStatus.DRAFT,),
    frozen_states=(),
)

SHOT_BUDGET_REQUEST_ALLOWED_TRANSITIONS: dict[
    ShotBudgetRequestStatus, frozenset[ShotBudgetRequestStatus]
] = SHOT_BUDGET_REQUEST_LIFECYCLE.allowed_transitions()
