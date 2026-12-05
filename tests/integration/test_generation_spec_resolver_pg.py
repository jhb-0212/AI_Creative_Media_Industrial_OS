"""DB → Resolver：真实 PostgreSQL 下的规格解析与篡改拒绝（ADR-R47 P0-1 / P0-2）。

这份测试回答的是上一轮 CI 绿但功能不可用的根因：**没有任何测试走过「从数据库读出
规格 → 解析 → 执行输入」这条链**。单元测试直接构造领域对象，拿不到信封
``schema_version`` 的真实取值；集成测试只验表约束与 ACL。于是「Worker 用 205 比
内容版本 1，拒掉库里每一份规格」这种全链路不可用，在测试上是隐形的。

五个判据：

1. 真实域角色 + 真实 RLS 下，库里的规格能被解析成执行输入；
2. 组织维度必须与租户一起注入——只注入租户时，「租户谓词 + 父项目 EXISTS」的
   规格策略会在组织租户下恒假；
3. 冻结参数随解析结果一起出来（WP-02 的入口）；
4. 正文被改而摘要不动 → ``spec-tampered``；
5. 内容版本不在支持集 → ``spec-schema-version-unsupported``，不做「尽力解读」。

播种走管理连接（超级用户），被测读写走 ``production_planning_role``——用超级用户
测 RLS 等于什么也没测（它会整体绕过策略）。
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
import sqlalchemy as sa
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
from services.production_planning.domain.generation_spec import (
    ShotSpecFacts,
    derive_spec,
)
from services.production_planning.repository.sqlalchemy_repos import (
    SqlAlchemyGenerationTaskRepository,
)
from tests.conftest import set_test_scope
from tests.integration.planning_seed import (
    SHOT_REVISION_INSERT,
    seed_episode,
    seed_organization,
    seed_project,
    seed_scene,
    seed_shot,
    seed_shot_spec,
    shot_revision_params,
)
from workers.generation.spec_resolver import RepositorySpecResolver, SpecUnresolvableError

_TENANT = uuid.UUID("00000000-0000-0000-0000-00000000c903")
_OTHER_TENANT = uuid.UUID("00000000-0000-0000-0000-00000000d903")


def _sqlstate(exc: Exception) -> str | None:
    return getattr(getattr(exc, "orig", None), "sqlstate", None)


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
    try:
        yield create_sessionmaker(eng)
    finally:
        await eng.dispose()


@pytest.fixture(scope="module")
async def chain(admin_sessionmaker, admin_engine: AsyncEngine) -> dict[str, Any]:
    """项目 → 集 → 场 → 镜头 → 修订 → LOCKED 规格 的完整归属链。"""
    run = uuid.uuid4().hex[:8]
    org_id = uuid.uuid4()
    project_id = f"proj-{run}"
    episode_id = f"ep-{run}"
    scene_id = f"scene-{run}"
    shot_id = f"shot-{run}"
    revision_id = f"rev-{run}"
    shot_spec_id = f"shot-spec-{run}"

    await seed_organization(admin_sessionmaker, org_id=org_id, tenant=_TENANT)
    # organization_id 非空是这条测试的关键：它让「父项目 EXISTS」真正受组织谓词
    # 约束，从而证明解析器必须同时注入两个维度。
    await seed_project(
        admin_sessionmaker, project_id=project_id, tenant=_TENANT, org_id=org_id
    )
    await seed_episode(
        admin_sessionmaker, episode_id=episode_id, project_id=project_id, tenant=_TENANT
    )
    await seed_scene(
        admin_sessionmaker,
        scene_id=scene_id,
        project_id=project_id,
        episode_id=episode_id,
        tenant=_TENANT,
    )
    await seed_shot(
        admin_sessionmaker,
        shot_id=shot_id,
        scene_id=scene_id,
        project_id=project_id,
        tenant=_TENANT,
        revision_ref=revision_id,
    )
    async with admin_sessionmaker() as session:
        await session.execute(
            sa.text(SHOT_REVISION_INSERT),
            shot_revision_params(
                entity_id=revision_id,
                shot_id=shot_id,
                project_id=project_id,
                episode_id=episode_id,
                scene_id=scene_id,
                tenant=_TENANT,
                revision_no=1,
            ),
        )
        await session.commit()
    await seed_shot_spec(
        admin_sessionmaker,
        entity_id=shot_spec_id,
        project_id=project_id,
        shot_revision_id=revision_id,
        tenant=_TENANT,
        status="LOCKED",
    )
    return {
        "org_id": org_id,
        "project_id": project_id,
        "shot_revision_id": revision_id,
        "shot_spec_id": shot_spec_id,
    }


def _facts(chain: dict[str, Any]) -> ShotSpecFacts:
    """与 ``planning_seed.SHOT_SPEC_INSERT`` 写入值逐字段一致的只读投影。"""
    return ShotSpecFacts(
        entity_id=chain["shot_spec_id"],
        project_id=chain["project_id"],
        shot_revision_id=chain["shot_revision_id"],
        aspect_ratio="16:9",
        camera_path="static",
        subject_paths="A",
        shot_size_changes="",
        locked_dimensions="",
        status="LOCKED",
    )


@pytest.fixture
def make_spec(prod_sessionmaker, chain) -> Any:
    """派生并写入一份规格；每个测试用不同的 seed 得到不同身份，互不冲突。"""

    async def _make(seed: int) -> tuple[Any, SimpleNamespace]:
        spec = derive_spec(
            shot_spec=_facts(chain),
            tenant_id=_TENANT,
            created_by="resolver-test",
            project_id=chain["project_id"],
            production_route_ref="route-1",
            constraint_snapshot_id="snap-1",
            model_adapter_ref="vendor/model-x",
            provider="vendor",
            media_type="image/png",
            generation_parameters={"seed": seed, "steps": 20},
        )
        async with prod_sessionmaker() as session:
            await set_test_scope(
                session, tenant_id=_TENANT, organization_id=chain["org_id"]
            )
            await SqlAlchemyGenerationTaskRepository(session).add_spec_reusing(spec)
            await session.commit()
        task = SimpleNamespace(
            entity_id=f"task-{seed}",
            tenant_id=_TENANT,
            organization_id=chain["org_id"],
            project_id=chain["project_id"],
            shot_revision_id=chain["shot_revision_id"],
            generation_spec_id=spec.generation_spec_id,
            prompt_ref=f"genspec:{spec.generation_spec_id}",
        )
        return spec, task

    return _make


async def test_resolver_reads_persisted_spec_through_real_rls(
    prod_sessionmaker, make_spec
) -> None:
    spec, task = await make_spec(seed=11)
    resolved = await RepositorySpecResolver(prod_sessionmaker).resolve(task)

    assert resolved.prompt == spec.prompt_text
    assert resolved.media_type == spec.media_type
    assert resolved.size == spec.size
    assert resolved.model_id == "vendor/model-x"
    assert resolved.provider == "vendor"
    # WP-02 的入口判据：冻结参数必须随解析结果一起出来。
    assert dict(resolved.generation_parameters) == {"seed": 11, "steps": 20}


async def test_resolver_hides_other_tenant(prod_sessionmaker, make_spec) -> None:
    _spec, task = await make_spec(seed=12)
    task.tenant_id = _OTHER_TENANT
    with pytest.raises(SpecUnresolvableError) as excinfo:
        await RepositorySpecResolver(prod_sessionmaker).resolve(task)
    assert excinfo.value.code == "spec-missing"


async def test_body_tamper_is_rejected(
    admin_engine: AsyncEngine, prod_sessionmaker, make_spec
) -> None:
    spec, task = await make_spec(seed=13)
    # 直接改正文、保留摘要列：这是「库层摘要只能证明写入时算过一次」的破绽。
    async with admin_engine.begin() as conn:
        await conn.execute(
            sa.text(
                "UPDATE production_planning.generation_specs "
                "SET prompt_text = :text WHERE entity_id = :eid"
            ),
            {"text": "被替换的正文。", "eid": spec.entity_id},
        )

    with pytest.raises(SpecUnresolvableError) as excinfo:
        await RepositorySpecResolver(prod_sessionmaker).resolve(task)
    assert excinfo.value.code == "spec-tampered"
    assert "prompt_sha256" in str(excinfo.value)


async def test_unsupported_content_version_fails_closed(
    admin_engine: AsyncEngine, prod_sessionmaker, make_spec
) -> None:
    spec, task = await make_spec(seed=14)
    async with admin_engine.begin() as conn:
        await conn.execute(
            sa.text(
                "UPDATE production_planning.generation_specs "
                "SET spec_schema_version = 99 WHERE entity_id = :eid"
            ),
            {"eid": spec.entity_id},
        )

    with pytest.raises(SpecUnresolvableError) as excinfo:
        await RepositorySpecResolver(prod_sessionmaker).resolve(task)
    assert excinfo.value.code == "spec-schema-version-unsupported"


async def test_repeated_resolution_is_identical(prod_sessionmaker, make_spec) -> None:
    """同一份规格反复解析（模拟重试 / 进程重启 / 任务重新领取）必须得到同一输入。

    这是「冻结」二字的可执行判据：如果解析结果依赖运行期状态（当前时间、进程内
    缓存、默认值回退），重试就可能换内容，而证据链无从对账。
    """
    spec, task = await make_spec(seed=16)
    resolver = RepositorySpecResolver(prod_sessionmaker)

    first = await resolver.resolve(task)
    second = await resolver.resolve(task)

    assert first == second
    assert first.prompt == spec.prompt_text
    assert dict(first.generation_parameters) == {"seed": 16, "steps": 20}


async def test_content_version_defaults_to_v1_for_existing_rows(
    admin_engine: AsyncEngine, prod_sessionmaker, make_spec
) -> None:
    """存量行（未显式写版本列）默认 v1，且摘要仍然自洽。

    这条钉住「引入版本列不会让存量规格集体变成被篡改」：v1 的哈希前缀与历史
    常量逐字节相同。
    """
    spec, task = await make_spec(seed=15)
    async with admin_engine.connect() as conn:
        version = (
            await conn.execute(
                sa.text(
                    "SELECT spec_schema_version FROM production_planning.generation_specs "
                    "WHERE entity_id = :eid"
                ),
                {"eid": spec.entity_id},
            )
        ).scalar_one()
    assert version == 1

    resolved = await RepositorySpecResolver(prod_sessionmaker).resolve(task)
    assert resolved.prompt == spec.prompt_text
