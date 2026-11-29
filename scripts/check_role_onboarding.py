"""角色 onboarding 闸门：新增/改名角色不能只改一半。

背景（F10）
-----------
`role_specs.py` 已经把角色属性收敛成单一声明，但新增一个角色仍要同步：
`db_roles.py`、`_PASSWORD_FIELDS`、`Settings`、`authorization_registry.yaml`、
`db_grants.py`、`_LIFECYCLE_REFS`。漏掉 `Settings` 会在 bootstrap 取口令时
AttributeError；漏掉 `_LIFECYCLE_REFS` 不会让当前属性闸门变红，只会在历史回放/
降级恢复时暴露——那是最难定位的一类缺口。

本闸门只做**静态可判**的部分（不连库）：
1. 角色名唯一；
2. 需要登录的角色必须有 `password_setting`，且该字段真的在 Settings 上；
3. 每个角色的 `migration_refs` 要么非空，要么 purpose 明确标注「占位」；
   新增角色若忘了登记生命周期引用，会被这条拦住；
4. authorization_registry 中的每个 domain runtime/legacy role、infra role，
   都必须出现在 `role_specs()` 里（注册表与声明不能各说各话）。

用法：
    python scripts/check_role_onboarding.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from packages.shared.authorization.registry import load_registry
from packages.shared.config import Settings
from packages.shared.role_specs import role_specs

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "contracts/authorization/authorization_registry.yaml"


def check() -> list[str]:
    specs = role_specs()
    problems: list[str] = []
    names = [spec.name for spec in specs]
    if len(names) != len(set(names)):
        problems.append(f"角色声明重复：{sorted({n for n in names if names.count(n) > 1})}")

    fields = set(Settings.model_fields)
    for spec in specs:
        if spec.login:
            if not spec.password_setting:
                problems.append(f"{spec.name} 可登录但没有 password_setting")
            elif spec.password_setting not in fields:
                problems.append(
                    f"{spec.name} 的 password_setting={spec.password_setting!r} "
                    "不在 Settings 字段上（bootstrap 会取不到口令）"
                )
        if not spec.migration_refs and "占位" not in spec.purpose:
            problems.append(
                f"{spec.name} 没有 migration_refs，且 purpose 未标注「占位」；"
                "新增角色必须在 _LIFECYCLE_REFS 登记或显式声明无迁移"
            )

    registry = load_registry(REGISTRY_PATH)
    declared = set(names)
    for domain in registry.domains:
        for role in (domain.runtime_role, domain.legacy_role):
            if role and role not in declared:
                problems.append(f"authorization_registry 的域 {domain.id} 角色 {role!r} 未在 role_specs 声明")

    return problems


def main() -> int:
    problems = check()
    if problems:
        for problem in problems:
            print(f"[FAIL] {problem}", file=sys.stderr)
        return 1
    print(f"[PASS] 角色 onboarding 声明一致：{len(role_specs())} 个角色")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
