"""角色 onboarding 闸门自身的回归测试。"""

from __future__ import annotations

from scripts import check_role_onboarding as module


def test_current_roles_are_consistent() -> None:
    assert module.check() == []


def test_registry_roles_exist_in_specs() -> None:
    from packages.shared.authorization.registry import load_registry
    from packages.shared.role_specs import role_specs

    registry = load_registry(module.REGISTRY_PATH)
    declared = {spec.name for spec in role_specs()}
    for domain in registry.domains:
        assert domain.runtime_role in declared
        if domain.legacy_role:
            assert domain.legacy_role in declared
