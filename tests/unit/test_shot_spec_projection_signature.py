"""跨域 ShotSpec 只读投影的列签名测试。

生产域通过显式 SQL 读 `project_planning.shot_specs`。这条路径的失效方式是
静默的：迁移加列/改列名后，SQL 仍能跑但字段变 NULL，或授权列与查询列漂移。
测试把「查询列」与「DB 角色 SELECT 授权列」钉在同一份声明上。
"""

from __future__ import annotations

from packages.shared.db_grants import DOMAIN_GRANTS, PRODUCTION_PLANNING
from services.production_planning.repository.sqlalchemy_repos import (
    SHOT_SPEC_SELECT_COLUMNS,
)


def test_shot_spec_projection_columns_are_granted() -> None:
    grant = next(
        g
        for g in DOMAIN_GRANTS[PRODUCTION_PLANNING]
        if g.schema == "project_planning"
        and g.table == "shot_specs"
        and "SELECT" in g.privileges
    )
    assert grant.columns is not None, "跨域 ShotSpec 读必须是列级授权，不能整表 SELECT"
    missing = sorted(set(SHOT_SPEC_SELECT_COLUMNS) - set(grant.columns))
    assert not missing, f"查询列未在授权列中: {missing}"


def test_shot_spec_projection_does_not_select_ungranted_columns() -> None:
    grant = next(
        g
        for g in DOMAIN_GRANTS[PRODUCTION_PLANNING]
        if g.schema == "project_planning"
        and g.table == "shot_specs"
        and "SELECT" in g.privileges
    )
    assert grant.columns is not None
    assert set(SHOT_SPEC_SELECT_COLUMNS) <= set(grant.columns)
