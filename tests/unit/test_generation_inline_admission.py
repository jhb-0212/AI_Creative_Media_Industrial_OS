"""内联提示词的生产准入（ADR-R47 §3 / P1-4）。

``inline:<正文>`` 让调用方自带提示词，从而绕过 ShotSpec→GenerationSpec 派生，
也就绕过了冻结输入、规格摘要与「同一任务不同时刻生成不同内容」的防线。因此
判据不是「有没有提示词形态校验」，而是：

1. **默认关闭**：未显式开启时，任何自报提示词都在写入前被拒；
2. **生产硬关**：即使配置把开关打开，``APP_ENV=production`` 仍不放行；
3. **拒绝发生在任务落库之前**：不能先建一条任务再回滚——那会留下一个「只有
   请求、没有执行依据」的悬空事实。

E2E / 本地联调走显式开启的装配（``allow_inline=True``），这是测试入口，不是
生产路径。
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from packages.errors.error_codes import DomainError
from packages.shared.config import Settings
from packages.shared.in_memory import InMemoryOutboxWriter, InMemoryRepository
from packages.shared.quality_profile import UNIFIED_HIGH_QUALITY
from services.production_planning.domain.enums import GenerationTaskStatus
from services.production_planning.domain.production_route import ProductionRoute
from services.production_planning.service.generation_service import GenerationService

_TENANT = uuid4()


def _route() -> ProductionRoute:
    return ProductionRoute(
        entity_id="route-1",
        created_by="td",
        tenant_id=_TENANT,
        route_id="route-1",
        project_id="proj-1",
        shot_id="shot-1",
        task_ref="task-1",
        route_type="IMAGE_TO_VIDEO",
        capability_ref="cap-1",
        basis_ref="basis-1",
        quality_profile_version=UNIFIED_HIGH_QUALITY,
    )


async def _request(service: GenerationService, **overrides: object):
    params: dict[str, object] = {
        "project_id": "proj-1",
        "shot_id": "shot-1",
        "shot_revision_id": "rev-1",
        "production_route_ref": "route-1",
        "model_adapter_ref": "adapter-1",
        "constraint_snapshot_id": "snap-1",
        "budget_ref": "shot-budget:budget-1",
        "prompt_ref": "inline:prompt-1",
        "created_by": "director",
        "tenant_id": _TENANT,
    }
    params.update(overrides)
    return await service.request_generation(**params)  # type: ignore[arg-type]


async def test_inline_is_rejected_by_default_before_any_write() -> None:
    repo = InMemoryRepository()
    outbox = InMemoryOutboxWriter()
    await repo.add(_route())
    service = GenerationService(repo, outbox)

    with pytest.raises(DomainError) as excinfo:
        await _request(service)

    assert "inline-generation-disabled" in str(excinfo.value)
    # 只有播种的路线；任务没有落库，也没有任何事件被登记。
    assert set(repo.snapshot()) == {"route-1"}
    assert outbox.events == []


async def test_inline_is_allowed_when_explicitly_enabled() -> None:
    repo = InMemoryRepository()
    outbox = InMemoryOutboxWriter()
    await repo.add(_route())
    service = GenerationService(repo, outbox, allow_inline=True)

    task = await _request(service)

    assert task.prompt_ref == "inline:prompt-1"
    assert task.status is GenerationTaskStatus.REQUESTED
    assert task.generation_spec_id is None


async def test_self_reported_prompt_without_inline_prefix_is_rejected() -> None:
    """开启准入也不接受任意自报形态：仍必须是 ``inline:`` 前缀。"""
    repo = InMemoryRepository()
    outbox = InMemoryOutboxWriter()
    await repo.add(_route())
    service = GenerationService(repo, outbox, allow_inline=True)

    with pytest.raises(DomainError) as excinfo:
        await _request(service, prompt_ref="prompt-without-prefix")
    assert "不是可自报的形态" in str(excinfo.value)


def test_default_setting_keeps_inline_closed() -> None:
    assert Settings(allow_inline_generation=False).inline_generation_allowed is False


def test_production_forces_inline_closed_even_when_switch_is_on() -> None:
    settings = Settings(allow_inline_generation=True, app_env="production")
    assert settings.inline_generation_allowed is False


def test_inline_can_be_enabled_outside_production() -> None:
    settings = Settings(allow_inline_generation=True, app_env="development")
    assert settings.inline_generation_allowed is True


def test_inline_policy_state_key_matches_wiring() -> None:
    """装配点与读取点的键必须一致。

    两边各写一个字面量是分层规则的代价（使用点不得 import apps）；代价就是
    必须有一处断言把它们钉死——否则改名后「装配说开、读取看不到」，症状是
    「配置改了但没生效」，比直接报错更难查。
    """
    from apps.api.wiring import INLINE_GENERATION_ALLOWED
    from services.production_planning.api.generation_routes import _INLINE_POLICY_STATE_KEY

    assert INLINE_GENERATION_ALLOWED == _INLINE_POLICY_STATE_KEY
