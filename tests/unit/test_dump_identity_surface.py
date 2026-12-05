"""身份面快照的判据用例。

锁住三件事：
1. ``diff`` 是双向的——只报「左有右无」会漏掉「右多了一层权限」，而那恰好是
   重建迁移链最危险的方向（悄悄放宽）。
2. 基线文件必须与当前集群一致：它是「回放等价」这一结论的存档，不是随手导出。
   基线过期时，后续任何「搬完之后比一比」都会拿一份错账本去比。
3. 各层都不能是空的：某层查询写错（例如字段别名写丢）会退化成空集，从而让
   比对恒等——这比报错更危险。

月度分区的折叠只允许消掉「月份名滚动」这一种差异（见 2026-12 修订口径）：
真实结构变化、分区数量变化、边界错误、非月度对象变化都必须继续报出来。
"""

from __future__ import annotations

import json
from typing import Any

from scripts.dump_identity_surface import SECTIONS, diff


def _bound(month: str) -> str:
    year, month_number = int(month[:4]), int(month[4:])
    next_year, next_number = (year + 1, 1) if month_number == 12 else (year, month_number + 1)
    return (
        f"FOR VALUES FROM ('{year:04d}-{month_number:02d}-01 00:00:00+08') "
        f"TO ('{next_year:04d}-{next_number:02d}-01 00:00:00+08')"
    )


def _month_surface(
    months: tuple[str, ...],
    *,
    extra_relation_acl: tuple[list[Any], ...] = (),
    bounds: dict[str, str] | None = None,
) -> dict[str, list[list[Any]]]:
    """构造一份只含 outbox 月度分区的身份面快照。"""
    partitions = [f"outbox.outbox_events_y{month}" for month in months]
    surface: dict[str, list[list[Any]]] = {
        "ownership": [["relation", "outbox.outbox_events", "postgres"]]
        + [["relation", partition, "postgres"] for partition in partitions],
        "relation_acl": [
            [partition, "SELECT", "app_role", False] for partition in partitions
        ]
        + [list(row) for row in extra_relation_acl],
        "policies": [
            [
                "outbox",
                f"outbox_events_y{month}",
                "tenant_isolation_outbox_events",
                "PERMISSIVE",
                "{public}",
                "ALL",
                "",
                "",
            ]
            for month in months
        ],
    }
    bound_map = {f"outbox_events_y{month}": _bound(month) for month in months}
    if bounds:
        bound_map.update(bounds)
    surface["partition_bounds"] = [
        [partition, bound_map[partition.split(".", 1)[1]]] for partition in partitions
    ]
    return surface


def test_diff_reports_both_directions() -> None:
    left = {"roles": [["a", True]], "policies": []}
    right = {"roles": [["b", True]], "policies": []}
    problems = diff(left, right)
    assert any("仅存在于左" in p for p in problems)
    assert any("仅存在于右" in p for p in problems)


def test_diff_detects_extra_privilege_only_on_right() -> None:
    """右侧多一条 GRANT = 放宽了权限；必须报，不能因「左侧没少东西」而放过。"""
    left = {"relation_acl": [["s.t", "SELECT", "app_role", False]]}
    right = {
        "relation_acl": [
            ["s.t", "SELECT", "app_role", False],
            ["s.t", "DELETE", "app_role", False],
        ]
    }
    problems = diff(left, right)
    assert len(problems) == 1
    assert "DELETE" in problems[0]


def test_diff_equal_payloads() -> None:
    payload = {"roles": [["a", True]], "policies": [["x", "Y"]]}
    assert diff(payload, json.loads(json.dumps(payload))) == []


def test_sections_are_the_documented_nine() -> None:
    assert SECTIONS == (
        "roles",
        "memberships",
        "ownership",
        "schema_acl",
        "relation_acl",
        "column_acl",
        "default_acl",
        "function_acl",
        "policies",
    )


def test_baseline_has_no_empty_layer_that_matters() -> None:
    from scripts.dump_identity_surface import _BASELINE_PATH

    baseline = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    for section in SECTIONS:
        assert section in baseline, f"基线缺层：{section}"
        assert baseline[section], f"基线层为空（区分不出「没有」与「查询写错」）：{section}"


# --------------------------------------------------------------------------- #
# 月度分区折叠：只许消掉月份名滚动，不许抹平真实差异
# --------------------------------------------------------------------------- #


def test_month_rollover_within_same_year_is_not_drift() -> None:
    """基线 {10月,11月} vs 活库 {11月,12月}：只差月份名，身份面没变。"""
    left = _month_surface(("202610", "202611"))
    right = _month_surface(("202611", "202612"))
    assert diff(left, right) == []


def test_month_rollover_across_year_is_not_drift() -> None:
    """基线 {11月,12月} vs 活库 {12月,次年1月}：跨年同样不算漂移。"""
    left = _month_surface(("202611", "202612"))
    right = _month_surface(("202612", "202701"))
    assert diff(left, right) == []


def test_same_month_structural_change_is_drift() -> None:
    """同一个月份的授权变了（多一条 DELETE）= 放宽，必须报。"""
    left = _month_surface(("202611", "202612"))
    right = _month_surface(
        ("202612", "202701"),
        extra_relation_acl=(("outbox.outbox_events_y202612", "DELETE", "app_role", False),),
    )
    problems = diff(left, right)
    assert any("DELETE" in problem for problem in problems)


def test_missing_month_partition_is_drift() -> None:
    """少建一个分区：折叠后仍按多重集比，数量不同必须报。"""
    left = _month_surface(("202611", "202612"))
    right = _month_surface(("202612",))
    assert diff(left, right)


def test_wrong_partition_bound_is_drift() -> None:
    """名字写 12 月、边界却覆盖 11 月：折叠看不出，靠 relpartbound 抓。"""
    left = _month_surface(("202611", "202612"))
    right = _month_surface(
        ("202612", "202701"),
        bounds={"outbox_events_y202612": _bound("202611")},
    )
    problems = diff(left, right)
    assert any("边界与其月份不符" in problem for problem in problems)


def test_unparsable_partition_bound_is_drift() -> None:
    """边界表达式看不懂时必须报错，不能静默跳过。"""
    left = _month_surface(("202612",))
    right = _month_surface(("202612",), bounds={"outbox_events_y202612": "FOR VALUES IN (1, 2)"})
    assert any("无法解析" in problem for problem in diff(left, right))


def test_default_partition_change_keeps_original_semantics() -> None:
    """非月度分区（default）不比月份，只按原语义逐条比。"""
    left = _month_surface(("202612",))
    right = _month_surface(("202612",))
    left["relation_acl"].append(["outbox.outbox_events_default", "SELECT", "app_role", False])
    right["relation_acl"].append(["outbox.outbox_events_default", "DELETE", "app_role", False])
    problems = diff(left, right)
    assert any("default" in problem for problem in problems)


def test_partition_without_parent_is_left_alone() -> None:
    """父表不在快照里，``foo_y202601`` 只是普通表名，不做折叠。"""
    left = {"relation_acl": [["s.foo_y202601", "SELECT", "app_role", False]]}
    right = {"relation_acl": [["s.foo_y202602", "SELECT", "app_role", False]]}
    assert diff(left, right)


def test_partition_indexes_fold_with_their_partition() -> None:
    """分区上的索引名同样逐月滚动（``..._y202611_aggregate_id_idx``），要一起折。"""

    def with_indexes(months: tuple[str, ...]) -> dict[str, list[list[Any]]]:
        surface = _month_surface(months)
        for month in months:
            for suffix in ("_pkey", "_aggregate_id_idx"):
                surface["ownership"].append(
                    ["relation", f"outbox.outbox_events_y{month}{suffix}", "postgres"]
                )
        return surface

    left = with_indexes(("202611", "202612"))
    right = with_indexes(("202612", "202701"))
    assert diff(left, right) == []


def test_partition_index_shape_change_is_drift() -> None:
    """折叠只改名字：某一侧少一个分区索引，仍是真实结构差异。"""
    left = _month_surface(("202611", "202612"))
    right = _month_surface(("202612", "202701"))
    for month in ("202611", "202612"):
        left["ownership"].append(
            ["relation", f"outbox.outbox_events_y{month}_aggregate_id_idx", "postgres"]
        )
    right["ownership"].append(
        ["relation", "outbox.outbox_events_y202612_aggregate_id_idx", "postgres"]
    )
    problems = diff(left, right)
    assert any("aggregate_id_idx" in problem for problem in problems)
