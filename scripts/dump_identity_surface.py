"""身份面快照与比对：把「集群身份长什么样」变成可 diff 的 JSON。

为什么需要它
------------
AUTHZ-7 的解除路径要求「把角色 DDL 从迁移里搬走」，而搬动 42 个迁移、238 处动作
的**前提**是能证明「搬完之后集群没变样」。靠人看 `pg_roles` 不行：真正的身份面
还包括成员关系、schema/表/列/函数的 ACL、默认权限、对象属主、以及每个策略里
引用到的角色——少看一层，「搬」就可能悄悄放宽某条权限。

因此本脚本把七层一次性拍平成有序 JSON，并提供 `--compare`：
同两份快照逐条比，差异按「层 + 对象」报出来，而不是一句"不一致"。

口径（刻意排除的东西）
----------------------
* 不比 ``grantor``：一次 GRANT 记住的是执行者的身份，而执行者在重建前后可能由
  bootstrap 或迁移发起，这属于**过程**，不是身份面的目标态。
* 不比 ``rolpassword``：口令哈希带随机盐，永远不相等；口令是否存在由
  ``identity_surface`` 的 ``password_present`` 布尔表达（有/无即可）。
* 不比 ``pg_authid`` 里系统角色（``pg_*``）与 ``postgres`` 自身。

月度分区的口径（2026-12 修订）
------------------------------
``outbox_events`` 一类表按 ``_yYYYYMM`` 逐月滚动建分区，全新集群只会建出「本月 +
次月」两个。基线是 11 月拍的（``y202611``/``y202612``），12 月重建后是
（``y202612``/``y202701``）——两次的分区**名称**本就不可比，但身份面要问的问题
（每个分区是否同样受 RLS、是否同样只有列级 UPDATE、策略是否一致）是可比的。

所以比对前把同一父表的月度子分区名折叠成 ``父表#month``，并按**多重集**而非
集合比较：少建/多建一个分区仍然报错（数量变了），只是不再报月份名。折叠只发生
在比较视图里，不改写快照、不改写库对象。

折叠不能覆盖「边界错」：名字写 12 月、边界却覆盖 11 月，折叠后看不出来。因此
快照额外采集 ``partition_bounds``（``pg_get_expr(relpartbound, oid)``），只用于
活库自洽校验（名字月份 = 下界月份、上界 = 次月 1 日）。它**不进入层比对**，
基线里没有这一段也不影响比对，不需要重生成基线。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import asyncpg  # type: ignore[import-untyped]

from packages.shared.config import get_settings

EXIT_EQUAL = 0
EXIT_DIFFERENT = 1
EXIT_BLOCKED = 2

_REPO_ROOT = Path(__file__).resolve().parents[1]
# 「回放等价」的存档：迁移链重建后必须仍然等于它，否则就是放宽或收紧过身份面。
_BASELINE_PATH = _REPO_ROOT / "data" / "migrations" / "identity_surface_baseline.json"

SECTIONS = (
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

# 月度子分区名：``<schema>.<parent>_y<YYYY><MM>``。只认 ``_y`` 前缀且月份合法，
# 年份前后的其它数字后缀（版本表 ``foo_v2``、年度表 ``bar_y2026``）不受影响。
_MONTH_PARTITION_RE = re.compile(
    r"^(?P<schema>[^.]+)\.(?P<table>.+)_y(?P<year>\d{4})(?P<month>\d{2})$"
)
# ``pg_get_expr(relpartbound)`` 的两种形态之一：``FOR VALUES FROM ('..') TO ('..')``。
# DEFAULT 分区返回 ``DEFAULT``，不参与边界校验。
_BOUND_EXPR_RE = re.compile(r"FROM \('([^']+)'\) TO \('([^']+)'\)")


def _or_public(role: str | None) -> str:
    # aclexplode 对 PUBLIC 返回 0（不是 NULL）；这里统一成字符串，避免 0/None
    # 两种空在 JSON 里表现不同导致假差异。
    return role if role else "PUBLIC"


async def _roles(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT a.rolname, a.rolcanlogin, a.rolsuper, a.rolcreatedb,
               a.rolcreaterole, a.rolbypassrls, a.rolinherit,
               (a.rolpassword IS NOT NULL) AS password_present
          FROM pg_authid a
         WHERE a.rolname NOT LIKE 'pg\\_%' AND a.rolname <> 'postgres'
        """
    )
    return [
        [
            row["rolname"],
            row["rolcanlogin"],
            row["rolsuper"],
            row["rolcreatedb"],
            row["rolcreaterole"],
            row["rolbypassrls"],
            row["rolinherit"],
            row["password_present"],
        ]
        for row in rows
    ]


async def _memberships(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT r.rolname AS granted, m.rolname AS member,
               a.admin_option, a.inherit_option, a.set_option
          FROM pg_auth_members a
          JOIN pg_roles r ON r.oid = a.roleid
          JOIN pg_roles m ON m.oid = a.member
         WHERE r.rolname NOT LIKE 'pg\\_%'
        """
    )
    return [
        [
            row["granted"],
            row["member"],
            row["admin_option"],
            row["inherit_option"],
            row["set_option"],
        ]
        for row in rows
    ]


async def _ownership(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT 'schema' AS kind, n.nspname AS object, r.rolname AS owner
          FROM pg_namespace n JOIN pg_roles r ON r.oid = n.nspowner
         WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'
        UNION ALL
        SELECT 'relation', n.nspname || '.' || c.relname, r.rolname
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_roles r ON r.oid = c.relowner
         WHERE n.nspname NOT LIKE 'pg\\_%'
        UNION ALL
        SELECT 'function', n.nspname || '.' || p.proname, r.rolname
          FROM pg_proc p
          JOIN pg_namespace n ON n.oid = p.pronamespace
          JOIN pg_roles r ON r.oid = p.proowner
         WHERE n.nspname NOT LIKE 'pg\\_%'
        """
    )
    return [[row["kind"], row["object"], row["owner"]] for row in rows]


def _acl_rows(rows: Iterable[asyncpg.Record], kind_col: str = "object") -> list[list[Any]]:
    return [[row[kind_col], row["privilege"], row["grantee"], row["is_grantable"]] for row in rows]


async def _schema_acl(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT n.nspname AS object, acl.privilege_type AS privilege,
               COALESCE(r.rolname, 'PUBLIC') AS grantee, acl.is_grantable
          FROM pg_namespace n, aclexplode(n.nspacl) acl
          LEFT JOIN pg_roles r ON r.oid = acl.grantee
         WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'
        """
    )
    return _acl_rows(rows)


async def _relation_acl(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT n.nspname || '.' || c.relname AS object,
               acl.privilege_type AS privilege,
               COALESCE(r.rolname, 'PUBLIC') AS grantee, acl.is_grantable
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace, aclexplode(c.relacl) acl
          LEFT JOIN pg_roles r ON r.oid = acl.grantee
         WHERE n.nspname NOT LIKE 'pg\\_%'
        """
    )
    return _acl_rows(rows)


async def _column_acl(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT n.nspname || '.' || c.relname || '.' || att.attname AS object,
               acl.privilege_type AS privilege,
               COALESCE(r.rolname, 'PUBLIC') AS grantee, acl.is_grantable
          FROM pg_attribute att
          JOIN pg_class c ON c.oid = att.attrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace,
          aclexplode(att.attacl) acl
          LEFT JOIN pg_roles r ON r.oid = acl.grantee
         WHERE n.nspname NOT LIKE 'pg\\_%' AND att.attacl IS NOT NULL
        """
    )
    return _acl_rows(rows)


async def _default_acl(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT COALESCE(n.nspname, '*') AS schema_name, d.defaclobjtype,
               COALESCE(r.rolname, 'PUBLIC') AS owner,
               acl.privilege_type AS privilege,
               COALESCE(g.rolname, 'PUBLIC') AS grantee
          FROM pg_default_acl d
          LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace
          JOIN pg_roles r ON r.oid = d.defaclrole,
          aclexplode(d.defaclacl) acl
          LEFT JOIN pg_roles g ON g.oid = acl.grantee
        """
    )
    return [
        [row["schema_name"], row["defaclobjtype"], row["owner"], row["privilege"], row["grantee"]]
        for row in rows
    ]


async def _function_acl(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT n.nspname || '.' || p.proname AS object,
               acl.privilege_type AS privilege,
               COALESCE(r.rolname, 'PUBLIC') AS grantee, acl.is_grantable
          FROM pg_proc p
          JOIN pg_namespace n ON n.oid = p.pronamespace, aclexplode(p.proacl) acl
          LEFT JOIN pg_roles r ON r.oid = acl.grantee
         WHERE n.nspname NOT LIKE 'pg\\_%'
        """
    )
    return _acl_rows(rows)


async def _policies(conn: asyncpg.Connection) -> list[list[Any]]:
    rows = await conn.fetch(
        """
        SELECT schemaname, tablename, policyname, permissive, roles::text AS roles,
               cmd, COALESCE(qual, '') AS qual, COALESCE(with_check, '') AS with_check
          FROM pg_policies
         WHERE schemaname NOT LIKE 'pg\\_%'
        """
    )
    return [
        [
            row["schemaname"],
            row["tablename"],
            row["policyname"],
            row["permissive"],
            row["roles"],
            row["cmd"],
            row["qual"],
            row["with_check"],
        ]
        for row in rows
    ]


async def _partition_bounds(conn: asyncpg.Connection) -> list[list[Any]]:
    """分区边界（仅分区子表）。不进层比对，只用于活库自洽校验，见文件头口径。"""
    rows = await conn.fetch(
        """
        SELECT n.nspname || '.' || c.relname AS object,
               pg_get_expr(c.relpartbound, c.oid) AS bound
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE c.relispartition AND n.nspname NOT LIKE 'pg\\_%'
        """
    )
    return [[row["object"], row["bound"]] for row in rows]


async def dump(conn: asyncpg.Connection) -> dict[str, list[list[Any]]]:
    """拍平整个身份面；每层按字符串排序，保证两次快照可直接逐条比对。"""
    surface: dict[str, list[list[Any]]] = {
        "roles": await _roles(conn),
        "memberships": await _memberships(conn),
        "ownership": await _ownership(conn),
        "schema_acl": await _schema_acl(conn),
        "relation_acl": await _relation_acl(conn),
        "column_acl": await _column_acl(conn),
        "default_acl": await _default_acl(conn),
        "function_acl": await _function_acl(conn),
        "policies": await _policies(conn),
        "partition_bounds": await _partition_bounds(conn),
    }
    for rows in surface.values():
        rows.sort(key=lambda row: json.dumps(row, ensure_ascii=False, default=str))
    return surface


def _relation_index(surface: dict[str, list[list[Any]]]) -> set[str]:
    """快照里出现过的全部关系名（含 schema 前缀）。

    父表是否「在本快照里存在」是判定月度子分区的唯一依据：只有父表也在场，
    ``parent_yYYYYMM`` 才是它的子分区；否则只是一个恰好带数字后缀的普通表。
    """
    names: set[str] = set()
    for row in surface.get("ownership") or []:
        if len(row) >= 2 and row[0] == "relation":
            names.add(str(row[1]))
    for row in surface.get("relation_acl") or []:
        if row:
            names.add(str(row[0]))
    for row in surface.get("policies") or []:
        if len(row) >= 2:
            names.add(f"{row[0]}.{row[1]}")
    for row in surface.get("column_acl") or []:
        if row:
            relation, _, _column = str(row[0]).rpartition(".")
            if relation:
                names.add(relation)
    return names


def _month_partition_map(surface: dict[str, list[list[Any]]]) -> dict[str, str]:
    """``{实际对象名: 折叠名}``；折叠名形如 ``outbox.outbox_events#month``。

    两步：先认出月度子分区本身，再把**挂在分区上的派生对象**（索引 ``_pkey`` /
    ``_aggregate_id_idx`` 等，名字只比分区多一个后缀）一并折到同一口径——
    它们随分区逐月重建，名字同样会滚，但授权与属主必须逐条对上。
    """
    relations = _relation_index(surface)
    partitions: dict[str, str] = {}
    for name in relations:
        match = _MONTH_PARTITION_RE.match(name)
        if match is None:
            continue
        if not 1 <= int(match["month"]) <= 12:
            continue
        parent = f"{match['schema']}.{match['table']}"
        if parent not in relations:
            continue
        partitions[name] = f"{parent}#month"
    mapping = dict(partitions)
    for name in relations:
        if name in partitions:
            continue
        for partition, folded in partitions.items():
            if name.startswith(f"{partition}_"):
                mapping[name] = f"{folded}{name[len(partition):]}"
                break
    return mapping


def _normalize_row(
    section: str, row: list[Any], mapping: dict[str, str]
) -> list[Any]:
    """把一行里的月度分区名换成折叠名；其它层/其它对象原样返回。"""
    if not mapping or not row:
        return row
    if section == "ownership":
        if row[0] == "relation" and len(row) >= 2 and str(row[1]) in mapping:
            return [row[0], mapping[str(row[1])], *row[2:]]
    elif section == "relation_acl":
        if str(row[0]) in mapping:
            return [mapping[str(row[0])], *row[1:]]
    elif section == "column_acl":
        relation, separator, column = str(row[0]).rpartition(".")
        if relation in mapping:
            return [f"{mapping[relation]}{separator}{column}", *row[1:]]
    elif section == "policies":
        qualified = f"{row[0]}.{row[1]}" if len(row) >= 2 else ""
        if qualified in mapping:
            # 策略行的 schema 与表名分列，折叠名去掉 schema 前缀再放回表名列。
            return [row[0], mapping[qualified].split(".", 1)[1], *row[2:]]
    return row


def _row_key(section: str, row: list[Any], mapping: dict[str, str]) -> str:
    return json.dumps(
        _normalize_row(section, row, mapping), ensure_ascii=False, default=str
    )


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _partition_bound_problems(side: str, surface: dict[str, list[list[Any]]]) -> list[str]:
    """活库自洽校验：月度分区的边界必须与它的名字对得上。

    名字说 ``y202612``、边界却从 11 月起，这类错误折叠后看不出来，只能拿目录
    里的 ``relpartbound`` 对。基线没有这一段时跳过（老快照仍然可比）。
    """
    problems: list[str] = []
    for row in surface.get("partition_bounds") or []:
        if len(row) < 2:
            continue
        name, expression = str(row[0]), str(row[1])
        match = _MONTH_PARTITION_RE.match(name)
        if match is None:  # default 分区与非月度分区不适用
            continue
        parsed = _BOUND_EXPR_RE.search(expression)
        if parsed is None:
            problems.append(
                f"partition_bounds {side}：{name} 的边界无法解析：{expression}"
            )
            continue
        year, month = int(match["year"]), int(match["month"])
        next_year, next_month = _next_month(year, month)
        expected_lower = date(year, month, 1).isoformat()
        expected_upper = date(next_year, next_month, 1).isoformat()
        lower, upper = parsed.group(1)[:10], parsed.group(2)[:10]
        if lower != expected_lower or upper != expected_upper:
            problems.append(
                f"partition_bounds {side}：{name} 的边界与其月份不符"
                f"（期望 [{expected_lower}, {expected_upper})，实际 [{lower}, {upper})）"
            )
    return problems


def diff(left: dict[str, list[list[Any]]], right: dict[str, list[list[Any]]]) -> list[str]:
    """逐层逐条比，返回人类可读差异（空 = 一致）。

    月度分区先折叠名称（见文件头口径），再按多重集比：数量变化仍然报错，
    月份名滚动不再误报。``partition_bounds`` 不参与层比对，只做自洽校验。
    """
    problems: list[str] = []
    left_mapping = _month_partition_map(left)
    right_mapping = _month_partition_map(right)
    for section in SECTIONS:
        left_rows = left.get(section, [])
        right_rows = right.get(section, [])
        left_set = Counter(_row_key(section, row, left_mapping) for row in left_rows)
        right_set = Counter(_row_key(section, row, right_mapping) for row in right_rows)
        for problem in sorted((left_set - right_set).elements()):
            problems.append(f"{section} 仅存在于左：{problem}")
        for problem in sorted((right_set - left_set).elements()):
            problems.append(f"{section} 仅存在于右：{problem}")
    problems.extend(_partition_bound_problems("左", left))
    problems.extend(_partition_bound_problems("右", right))
    return problems


async def _dump_from_settings() -> dict[str, list[list[Any]]]:
    settings = get_settings()
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
    )
    try:
        return await dump(conn)
    finally:
        await conn.close()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="身份面快照 / 比对")
    parser.add_argument("--dump", metavar="PATH", help="把快照写入 JSON 文件")
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("LEFT", "RIGHT"),
        help="比较两份快照 JSON（LEFT 减 RIGHT 与 RIGHT 减 LEFT 都报）",
    )
    parser.add_argument("--summary", action="store_true", help="只打印各层条数")
    parser.add_argument(
        "--check-baseline",
        action="store_true",
        help="把活库快照与 data/migrations/identity_surface_baseline.json 比对",
    )
    args = parser.parse_args(argv)

    if args.compare:
        left = json.loads(Path(args.compare[0]).read_text(encoding="utf-8"))
        right = json.loads(Path(args.compare[1]).read_text(encoding="utf-8"))
        problems = diff(left, right)
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"[{'EQUAL' if not problems else 'DIFFERENT'}] 差异 {len(problems)} 条")
        return EXIT_EQUAL if not problems else EXIT_DIFFERENT

    try:
        surface = asyncio.run(_dump_from_settings())
    except (asyncpg.PostgresError, OSError) as exc:
        print(f"[BLOCKED-ENV] 连不上库：{exc}", file=sys.stderr)
        return EXIT_BLOCKED

    if args.summary or not (args.dump or args.check_baseline):
        counts = {key: len(surface[key]) for key in SECTIONS}
        print(json.dumps(counts, ensure_ascii=False, indent=2))
    if args.dump:
        Path(args.dump).write_text(
            json.dumps(surface, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
        print(f"[DUMP] {args.dump}")

    if args.check_baseline:
        if not _BASELINE_PATH.exists():
            print(f"[BLOCKED] 基线不存在：{_BASELINE_PATH}", file=sys.stderr)
            return EXIT_BLOCKED
        problems = diff(json.loads(_BASELINE_PATH.read_text(encoding="utf-8")), surface)
        for problem in problems[:50]:
            print(problem, file=sys.stderr)
        print(f"[{'PASS' if not problems else 'DRIFT'}] 与基线差异 {len(problems)} 条")
        if problems:
            return EXIT_DIFFERENT
    return EXIT_EQUAL


if __name__ == "__main__":
    raise SystemExit(main())
