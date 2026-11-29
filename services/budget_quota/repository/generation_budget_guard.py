"""生成预算准入的数据属主实现（ADR-R49 §3）。

这个模块只做一件事：证明 ``budget_ref`` 指向一笔**已经批准并已入 RESERVE**的
预算。它不替生成域做决定，也不修改账本；端口协议在
``packages/shared/budget_ports.py``，装配在 ``apps/api/wiring.py``。

为什么必须在生成受理时校验，而不是「审批时已经预留了」就算
----------------------------------------------------------
审批预留证明「钱被占住了」，但不证明「这次生成用的就是它」：``budget_ref``
若仍是自由字符串，调用方可以写任意值，任务与账本之间没有可验证的绑定。
本模块把那条隐式假设变成 SQL 事实：引用可解析 → 申请 APPROVED → 同项目/镜头
→ 存在指向该申请的 RESERVE 流水。任一不成立即拒绝受理。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from packages.errors.error_codes import DomainError, ErrorRegistry
from services.budget_quota.domain.enums import ShotBudgetRequestStatus
from services.budget_quota.repository.sqlalchemy_repos import (
    SqlAlchemyBudgetLedgerRepository,
    SqlAlchemyShotBudgetRequestRepository,
)

BUDGET_REF_PREFIX = "shot-budget:"


def parse_budget_ref(budget_ref: str) -> str:
    """把 ``shot-budget:<request_id>`` 解析成 request_id（fail-closed）。

    不接受裸 id、URL、空串或其它前缀：格式本身就是「这是预算引用而不是
    任意标签」的声明。宽松解析会让两种语义（引用 vs 备注）再次混在一个字段里。
    """
    value = (budget_ref or "").strip()
    if not value.startswith(BUDGET_REF_PREFIX):
        raise DomainError(
            ErrorRegistry.VALIDATION_ERROR,
            detail=(
                f"budget_ref={value!r} 不是可验证的预算引用："
                f"必须形如 {BUDGET_REF_PREFIX}<request_id>"
            ),
        )
    request_id = value[len(BUDGET_REF_PREFIX) :].strip()
    if not request_id or len(request_id) > 64:
        raise DomainError(
            ErrorRegistry.VALIDATION_ERROR,
            detail=f"budget_ref={value!r} 的 request_id 为空或超过 64 字符",
        )
    return request_id


def assert_reservation_eligible(
    *,
    request: Any,
    reservation: Any | None,
    project_id: str,
    shot_id: str,
) -> str:
    """纯判定：预算申请 + RESERVE 流水是否可作为生成准入依据。

    从 IO 中拆出来是为了让「什么算合格」可单测，而不是必须起一个 PostgreSQL
    才能验证。错误文案分层：状态不对 / 归属不对 / 账本缺失各有独立语义，
    调用方不需要从一句笼统的「预算不可用」猜测修法。
    """
    if request.status is not ShotBudgetRequestStatus.APPROVED:
        raise DomainError(
            ErrorRegistry.VALIDATION_ERROR,
            detail=(
                f"预算申请 {request.request_id} 当前为 {request.status.value}，"
                "只有 APPROVED 的申请可以作为生成准入依据"
            ),
        )
    if request.project_id != project_id or request.shot_id != shot_id:
        raise DomainError(
            ErrorRegistry.AUTH_SCOPE_DENIED,
            detail=(
                f"预算申请 {request.request_id} 绑定 {request.project_id}/{request.shot_id}，"
                f"与生成请求 {project_id}/{shot_id} 不一致"
            ),
        )
    if reservation is None:
        raise DomainError(
            ErrorRegistry.VALIDATION_ERROR,
            detail=(
                f"预算申请 {request.request_id} 已批准但没有 RESERVE 流水："
                "申请与账本不一致，拒绝生成受理"
            ),
        )
    return str(reservation.entity_id)


class SqlAlchemyGenerationBudgetGuard:
    """在**已注入租户上下文**的只读会话上做生成准入判定。

    会话由调用方（路由依赖）提供：租户上下文只能由统一依赖注入（SCOPE-4），
    本模块不自己 ``SET`` 作用域。它也不会提交/回滚会话——只读事务的生命周期
    归路由依赖所有。
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def assert_reserved(
        self,
        *,
        project_id: str,
        shot_id: str,
        budget_ref: str,
        tenant_id: object,
    ) -> str:
        # tenant_id 只用于「调用方必须显式给出作用域」的契约检查；真正的可见性
        # 由会话上的 RLS 上下文裁决，不能靠这个参数做过滤。
        if tenant_id is None:
            raise DomainError(
                ErrorRegistry.AUTH_SCOPE_DENIED,
                detail="预算准入缺少租户作用域",
            )
        request_id = parse_budget_ref(budget_ref)
        request = await SqlAlchemyShotBudgetRequestRepository(
            self._session
        ).get_by_request_id(request_id)
        if request is None:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail=f"budget_ref 指向的预算申请不存在或不可见: {request_id}",
            )
        reservation = await SqlAlchemyBudgetLedgerRepository(
            self._session
        ).find_reserve_for_approval(request.entity_id)
        return assert_reservation_eligible(
            request=request,
            reservation=reservation,
            project_id=project_id,
            shot_id=shot_id,
        )


def build_generation_budget_guard(session: AsyncSession) -> SqlAlchemyGenerationBudgetGuard:
    """组合根使用的 factory（只依赖一个已作用域化的会话）。"""
    return SqlAlchemyGenerationBudgetGuard(session)


__all__ = [
    "BUDGET_REF_PREFIX",
    "SqlAlchemyGenerationBudgetGuard",
    "assert_reservation_eligible",
    "build_generation_budget_guard",
    "parse_budget_ref",
]
