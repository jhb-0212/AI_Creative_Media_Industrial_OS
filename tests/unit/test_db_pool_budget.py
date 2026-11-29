"""连接池预算必须按「每进程 6 个域池」计算，且新增池不能静默漏算。"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from scripts import check_db_pool_budget as module


def test_budget_multiplies_by_domain_pools() -> None:
    budget = module.compute_budget(
        pool_size=10,
        max_overflow=20,
        replicas=1,
        max_connections=300,
        reserve=30,
    )
    assert budget["per_process"] == 180
    assert budget["total"] == 180
    assert budget["headroom"] == 90


def test_three_replicas_with_default_pool_is_rejected() -> None:
    budget = module.compute_budget(
        pool_size=10,
        max_overflow=20,
        replicas=3,
        max_connections=300,
        reserve=30,
    )
    assert budget["total"] == 540
    assert budget["headroom"] == -270


def test_three_replicas_with_reduced_pool_fits() -> None:
    budget = module.compute_budget(
        pool_size=5,
        max_overflow=10,
        replicas=3,
        max_connections=300,
        reserve=0,
    )
    assert budget["total"] == 270
    assert budget["headroom"] == 30


def test_invalid_params_raise() -> None:
    with pytest.raises(ValueError):
        module.compute_budget(
            pool_size=0,
            max_overflow=0,
            replicas=1,
            max_connections=300,
            reserve=0,
        )


def test_api_pool_count_matches_created_sessionmakers() -> None:
    """`API_POOL_COUNT` 是预算公式的隐式常量，必须与真实创建的池同步。

    扫描 `database.py` 中 `create_*_engine(` 的调用点；新增一个域池却忘记
    更新 `API_POOL_COUNT` 时，预算会再次少算，而所有单测仍然绿。
    """
    repo_root = Path(__file__).resolve().parents[2]
    source = (repo_root / "packages/shared/database.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id.startswith("create_") and func.id.endswith("_engine"):
            calls.add(func.id)
    # create_relay_engine 属 relay 进程；qc maintenance/scheduler 是独立维护进程。
    # 其余每个 `create_<domain>_engine` 都对应 API lifespan 中的一个池。
    domain_calls = calls - {
        "create_async_engine",  # SQLAlchemy 自身，不是本仓库的池工厂
        "create_relay_engine",
        "create_qc_maintenance_engine",
        "create_qc_scheduler_engine",
    }
    assert len(domain_calls) == module.API_POOL_COUNT, (
        f"API_POOL_COUNT={module.API_POOL_COUNT}，但 database.py 中有 "
        f"{len(domain_calls)} 个 create_*_engine：{sorted(domain_calls)}"
    )
