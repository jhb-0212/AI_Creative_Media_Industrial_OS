"""GenerationSpec 的**活库**授权与隔离证据（ADR-R47 P2）。

前面的 ``test_generation_spec_pg.py`` 用管理连接证明「结构性约束存在」；
本文件换到真实域角色 ``production_planning_role``，证明两条**只能靠活库**
才能验证的事实：

1. 规格表对生产域是 ``SELECT + INSERT``：改写（UPDATE）与删除（DELETE）必须在
   ACL 层就被拒（42501），不能等应用层自觉；
2. 组织/租户 RLS 真实生效：切到租户 B 的会话读不到租户 A 的规格，也不能借
   INSERT 把行写进别人的租户。

为什么不用管理连接测 RLS：超级用户与表属主可以绕过 RLS，用它们测等于什么
都没测。``FORCE ROW LEVEL SECURITY`` 只对属主生效，对超级用户仍然无效——
所以本文件必须使用域角色连接。
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from packages.shared.database import (
    build_migration_url,
    create_production_planning_engine,
    create_sessionmaker,
)
from tests.conftest import set_test_scope

_INSUFFICIENT_PRIVILEGE = "42501"

_TENANT_A = uuid.UUID("00000000-0000-0000-0000-00000000a902")
_TENANT_B = uuid.UUID("00000000-0000-0000-0000-00000000b902")


def _sqlstate(exc: DBAPIError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


@pytest.fixture(scope="module")
async def admin_engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(build_migration_url(), pool_pre_ping=True)
    try:
        yield eng
    finally:
        await eng.dispose()


@pytest.fixture(scope="module")
async def prod_sessionmaker() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_production_planning_engine()
    sm = create_sessionmaker(eng)
    try:
        yield sm
    finally:
        await eng.dispose()


async def _seed_tenant(
    engine: AsyncEngine, *, tenant: uuid.UUID, tag: str, now: datetime
) -> dict[str, str]:
    project_id = f"iso-proj-{tag}"
    spec_id = f"gs1_iso_{tag}"
    async with engine.begin() as conn:
        await conn.execute(
            sa.text(
                "INSERT INTO project_planning.projects "
                "(entity_id, entity_type, schema_version, entity_version, status, "
                " owner_module, tenant_id, created_at, created_by, updated_at, "
                " project_name, project_tier, organization_id) "
                "VALUES (:pid, 'Project', 205, 1, 'DRAFT', 'project_planning', "
                " :tid, :now, 'iso-seeder', :now, :name, 'B', NULL) "
                "ON CONFLICT (entity_id) DO NOTHING"
            ),
            {"pid": project_id, "tid": tenant, "now": now, "name": f"隔离样本-{tag}"},
        )
        await conn.execute(
            sa.text(
                "INSERT INTO production_planning.generation_specs "
                "(entity_id, entity_type, schema_version, entity_version, status, "
                " owner_module, tenant_id, created_at, created_by, updated_at, "
                " generation_spec_id, project_id, shot_revision_id, shot_spec_id, "
                " production_route_ref, constraint_snapshot_id, template_version, "
                " derivation_version, size_policy_id, size_policy_version, model_id, "
                " provider, generation_parameters, prompt_text, negative_prompt, "
                " media_type, size, aspect_ratio, spec_sha256, prompt_sha256) "
                "VALUES (:eid, 'GenerationSpec', 205, 1, 'NO_LIFECYCLE', "
                " 'production-planning', :tid, :now, 'iso-seeder', :now, "
                " :sid, :pid, 'rev-iso', 'shot-spec-iso', 'route-iso', 'snap-iso', "
                " 'afs-shot-spec-v1', 'afs-derive-v1', 'afs-default', '1', "
                " 'vendor/model-x', 'vendor', '{}', :prompt, NULL, "
                " 'image/png', '1280x720', '16:9', :sha, :sha) "
                "ON CONFLICT (entity_id) DO NOTHING"
            ),
            {
                "eid": spec_id,
                "sid": spec_id,
                "pid": project_id,
                "tid": tenant,
                "now": now,
                "prompt": f"{tag} 的冻结提示词",
                "sha": "b" * 64,
            },
        )
    return {"tenant": str(tenant), "project_id": project_id, "spec_id": spec_id}


@pytest.fixture(scope="module")
async def seeded(admin_engine: AsyncEngine) -> dict[str, dict[str, str]]:
    now = datetime.now(UTC)
    return {
        "a": await _seed_tenant(admin_engine, tenant=_TENANT_A, tag="a", now=now),
        "b": await _seed_tenant(admin_engine, tenant=_TENANT_B, tag="b", now=now),
    }


async def test_rls_hides_the_other_tenant(
    prod_sessionmaker: async_sessionmaker[AsyncSession], seeded: dict[str, dict[str, str]]
) -> None:
    async with prod_sessionmaker() as session:
        await set_test_scope(session, tenant_id=_TENANT_A)
        ids = (
            (
                await session.execute(
                    sa.text(
                        "SELECT entity_id FROM production_planning.generation_specs "
                        "ORDER BY entity_id"
                    )
                )
            )
            .scalars()
            .all()
        )
        assert seeded["a"]["spec_id"] in ids
        assert seeded["b"]["spec_id"] not in ids

    async with prod_sessionmaker() as session:
        await set_test_scope(session, tenant_id=_TENANT_B)
        ids = (
            (
                await session.execute(
                    sa.text(
                        "SELECT entity_id FROM production_planning.generation_specs "
                        "ORDER BY entity_id"
                    )
                )
            )
            .scalars()
            .all()
        )
        assert seeded["b"]["spec_id"] in ids
        assert seeded["a"]["spec_id"] not in ids


async def test_update_and_delete_are_denied_at_acl(
    prod_sessionmaker: async_sessionmaker[AsyncSession], seeded: dict[str, dict[str, str]]
) -> None:
    async with prod_sessionmaker() as session:
        await set_test_scope(session, tenant_id=_TENANT_A)
        with pytest.raises(DBAPIError) as update:
            await session.execute(
                sa.text(
                    "UPDATE production_planning.generation_specs "
                    "SET prompt_text='篡改的提示词' WHERE entity_id=:eid"
                ),
                {"eid": seeded["a"]["spec_id"]},
            )
        assert _sqlstate(update.value) == _INSUFFICIENT_PRIVILEGE

        # 失败语句会把事务置为 aborted，后续语句只会报 25P02；先回滚再验下一条，
        # 否则测到的是「事务状态」而不是「权限判定」。
        await session.rollback()

        with pytest.raises(DBAPIError) as delete:
            await session.execute(
                sa.text("DELETE FROM production_planning.generation_specs WHERE entity_id=:eid"),
                {"eid": seeded["a"]["spec_id"]},
            )
        assert _sqlstate(delete.value) == _INSUFFICIENT_PRIVILEGE


async def test_insert_into_foreign_tenant_is_rejected(
    prod_sessionmaker: async_sessionmaker[AsyncSession], seeded: dict[str, dict[str, str]]
) -> None:
    """切到租户 B 却带租户 A 的 tenant_id：RLS 的 WITH CHECK 必须拒绝。"""
    row = f"gs1_cross_{uuid.uuid4().hex[:8]}"
    async with prod_sessionmaker() as session:
        await set_test_scope(session, tenant_id=_TENANT_B)
        with pytest.raises(DBAPIError) as denied:
            await session.execute(
                sa.text(
                    "INSERT INTO production_planning.generation_specs "
                    "(entity_id, entity_type, schema_version, entity_version, status, "
                    " owner_module, tenant_id, created_at, created_by, updated_at, "
                    " generation_spec_id, project_id, shot_revision_id, shot_spec_id, "
                    " production_route_ref, constraint_snapshot_id, template_version, "
                    " derivation_version, size_policy_id, size_policy_version, model_id, "
                    " provider, generation_parameters, prompt_text, negative_prompt, "
                    " media_type, size, aspect_ratio, spec_sha256, prompt_sha256) "
                    "VALUES (:eid, 'GenerationSpec', 205, 1, 'NO_LIFECYCLE', "
                    " 'production-planning', :tid, :now, 'iso-prober', :now, "
                    " :sid, :pid, 'rev-iso', 'shot-spec-iso', 'route-iso', 'snap-iso', "
                    " 'afs-shot-spec-v1', 'afs-derive-v1', 'afs-default', '1', "
                    " 'vendor/model-x', 'vendor', '{}', '跨租户写入尝试', NULL, "
                    " 'image/png', '1280x720', '16:9', :sha, :sha)"
                ),
                {
                    "eid": row,
                    "sid": row,
                    "tid": _TENANT_A,
                    "pid": seeded["a"]["project_id"],
                    "now": datetime.now(UTC),
                    "sha": "c" * 64,
                },
            )
        assert _sqlstate(denied.value) == _INSUFFICIENT_PRIVILEGE
