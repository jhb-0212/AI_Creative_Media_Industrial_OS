"""Gate 角色分离的纯授权断言（不依赖 PostgreSQL/Redis）。

ACT-GATE-NEG-001 的运行时第一层：非授权角色在 `authorize()` 处被拒，
而不是进入 GateService 后再靠业务 if 拦。第二层（请求体不能伪造
`decided_by`）由路由签名保证：请求模型没有该字段，`decided_by` 只取
验签后的 `Principal.subject_id`。
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from packages.errors.error_codes import DomainError
from packages.identity.principal import Principal
from services.identity_access.rbac import authorize


def _principal(role: str) -> Principal:
    return Principal(
        subject_id="neg-subject",
        tenant_id=uuid4(),
        roles=frozenset({role}),
        capabilities=frozenset({"*"}),
    )


def test_gate_approve_rejects_non_authorized_role() -> None:
    with pytest.raises(DomainError):
        authorize("PRODUCTION.GATE.APPROVE", _principal("编剧"))


def test_gate_approve_rejects_empty_roles() -> None:
    with pytest.raises(DomainError):
        authorize(
            "PRODUCTION.GATE.APPROVE",
            Principal(subject_id="nobody", tenant_id=uuid4(), capabilities=frozenset({"*"})),
        )


def test_gate_approve_allows_authorized_human_role() -> None:
    """合法 Gate 职责角色必须能通过；只测负向会把“永久 403”当成正确。"""
    principal = _principal("导演")
    result = authorize("PRODUCTION.GATE.APPROVE", principal)
    assert result.subject_id == principal.subject_id


def test_gate_approve_allows_internal_qc_role() -> None:
    principal = _principal("内部 QC")
    result = authorize("PRODUCTION.GATE.APPROVE", principal)
    assert result.subject_id == principal.subject_id
