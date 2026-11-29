"""负向测试可追溯闸门：契约里声明的 `negative_test_id` 必须有着落。

为什么需要独立闸门
------------------
`contract_check.py` 能证明 action_registry 的内部一致，但不能证明
`negative_test_id` 对应的测试真的存在——108 个 ID 里此前只有 3 处注释引用，
`contract_check` 照样 PASS。这正是「契约 PASS = 负向用例存在」的假绿：
声明了拒绝语义，却没有任何可复算的用例证明它真的拒绝。

判定规则
--------
- 对每个 ACTIVE 且 risk_level ∈ {CRITICAL, HIGH} 的动作，必须二选一：
  1. `bindings.<negative_test_id>` 指向真实存在的测试函数；
  2. `uncovered.<negative_test_id>` 显式登记缺口与原因（不得静默漏项）。
- 绑定指向不存在的文件/函数 → FAIL（防止「写了个不存在的测试」）。
- 未知 ID、重复绑定、绑定 action_key 与 registry 不一致 → FAIL。
- 未覆盖项会打印数量；它不阻塞合并，但让「契约 PASS」不再被误读为已验收。
  这是刻意的：缺口必须可见，不能用一条假绑定把它涂绿。

用法：
    python scripts/check_negative_test_binding.py
    python scripts/check_negative_test_binding.py --strict  # 有 uncovered 即 FAIL
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "contracts/action_registry/action_registry.yaml"
BINDING = ROOT / "contracts/action_registry/negative_test_binding.yaml"
RISK_REQUIRED = frozenset({"CRITICAL", "HIGH"})


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} 顶层必须是 mapping")
    return data


def _test_exists(nodeid: str) -> bool:
    """校验 ``path::func`` 指向真实测试函数（不依赖 pytest 收集）。"""
    if "::" not in nodeid:
        return False
    rel, func = nodeid.split("::", 1)
    path = ROOT / rel
    if not path.is_file() or path.suffix != ".py":
        return False
    # 允许 async def / def，允许 test_ 前缀；参数化不影响函数定义。
    pattern = re.compile(rf"^\s*(?:async\s+)?def\s+{re.escape(func)}\s*\(", re.MULTILINE)
    return pattern.search(path.read_text(encoding="utf-8")) is not None


def check() -> tuple[int, list[str]]:
    registry = _load_yaml(REGISTRY)["actions"]
    binding = _load_yaml(BINDING)
    bound: dict[str, dict[str, Any]] = binding.get("bindings") or {}
    uncovered: dict[str, dict[str, Any]] = binding.get("uncovered") or {}

    problems: list[str] = []
    expected: dict[str, dict[str, Any]] = {
        a["negative_test_id"]: a
        for a in registry
        if a.get("status") == "ACTIVE" and a.get("risk_level") in RISK_REQUIRED
    }

    for nid, spec in bound.items():
        if nid not in expected:
            problems.append(f"未知/不适用绑定：{nid}（不是 ACTIVE 的 CRITICAL/HIGH 动作）")
            continue
        if spec.get("action_key") != expected[nid]["action_key"]:
            problems.append(
                f"{nid} 绑定 action_key={spec.get('action_key')!r}，"
                f"registry 为 {expected[nid]['action_key']!r}"
            )
        nodeid = str(spec.get("test") or "")
        if not _test_exists(nodeid):
            problems.append(f"{nid} 指向不存在的测试：{nodeid!r}")

    for nid, spec in uncovered.items():
        if nid not in expected:
            problems.append(f"未知/不适用缺口：{nid}（不是 ACTIVE 的 CRITICAL/HIGH 动作）")
            continue
        if spec.get("action_key") != expected[nid]["action_key"]:
            problems.append(f"{nid} 缺口 action_key 与 registry 不一致")
        if len(str(spec.get("reason") or "").strip()) < 20:
            problems.append(f"{nid} 缺口原因过短（必须可审计，不能写“待补”）")

    overlap = set(bound) & set(uncovered)
    if overlap:
        problems.append(f"同一 ID 既绑定又登记缺口：{sorted(overlap)}")

    missing = sorted(set(expected) - set(bound) - set(uncovered))
    if missing:
        problems.append(f"未登记的 CRITICAL/HIGH 负向 ID：{missing}")

    print(
        f"[INFO] CRITICAL/HIGH ACTIVE 动作 {len(expected)} 个："
        f"已绑定 {len(set(bound) & set(expected))} / 显式缺口 {len(set(uncovered) & set(expected))}"
    )
    for problem in problems:
        print(f"[FAIL] {problem}", file=sys.stderr)
    return (1 if problems else 0), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="存在 uncovered 也 FAIL（用于补齐后的收紧阶段）",
    )
    args = parser.parse_args(argv)
    code, _ = check()
    if code:
        return code
    binding = _load_yaml(BINDING)
    uncovered = binding.get("uncovered") or {}
    if args.strict and uncovered:
        print(
            f"[FAIL] --strict：仍有 {len(uncovered)} 个 CRITICAL/HIGH 负向用例未绑定",
            file=sys.stderr,
        )
        return 1
    print("[PASS] 负向测试绑定台账完整且引用可解析")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
