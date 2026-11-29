"""负向测试绑定闸门自身的负向测试。

闸门不能只会说 PASS：这里验证「引用一个不存在的测试」会被识别，
以及当前台账至少对 CRITICAL/HIGH 动作有显式着落。
"""

from __future__ import annotations

from scripts import check_negative_test_binding as module


def test_current_ledger_is_well_formed() -> None:
    code, problems = module.check()
    assert code == 0, problems


def test_fake_test_nodeid_is_rejected() -> None:
    assert not module._test_exists("tests/unit/test_rbac_runtime.py::test_does_not_exist")
    assert not module._test_exists("tests/unit/not_a_file.py::test_x")
    assert not module._test_exists("tests/unit/test_rbac_runtime.py")


def test_known_test_nodeid_is_accepted() -> None:
    assert module._test_exists(
        "tests/unit/test_rbac_runtime.py::test_gate_approve_forbidden_for_non_authorized_role"
    )
