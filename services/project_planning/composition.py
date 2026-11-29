"""项目规划服务的唯一装配入口。

API 路由只依赖用例服务与这个组合函数；具体 repository 实现留在本模块。
这不是“多一层 DTO”，而是把“谁认识具体仓储”收在一个可审计的服务边界里：
路由不再 import 仓储，仓储替身/迁移只改这里。

注意：本模块仍属于 project_planning 服务内部，`architecture_check` 的跨服务
规则不受影响；它只收敛服务内 `api → repository` 的直接依赖。
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from services.project_planning.repository.episode_sqlalchemy_repo import (
    SqlAlchemyEpisodeRepository,
)
from services.project_planning.repository.script_sqlalchemy_repo import (
    SqlAlchemyScriptRepository,
)
from services.project_planning.repository.shot_planning_sqlalchemy_repos import (
    SqlAlchemyConstraintPackRepository,
    SqlAlchemyReworkTaskRepository,
    SqlAlchemySceneRepository,
    SqlAlchemyShotDraftRepository,
    SqlAlchemyShotRepository,
    SqlAlchemyShotRevisionRepository,
    SqlAlchemyShotSpecRepository,
)
from services.project_planning.repository.sqlalchemy_outbox_writer import (
    SqlAlchemyOutboxWriter,
)
from services.project_planning.repository.sqlalchemy_repo import SqlAlchemyProjectRepository
from services.project_planning.service.constraint_pack_service import ConstraintPackService
from services.project_planning.service.episode_service import EpisodeService
from services.project_planning.service.project_service import ProjectService
from services.project_planning.service.rework_task_service import ReworkTaskService
from services.project_planning.service.scene_service import SceneService
from services.project_planning.service.script_service import ScriptService
from services.project_planning.service.shot_draft_service import ShotDraftService
from services.project_planning.service.shot_service import ShotService
from services.project_planning.service.shot_spec_service import ShotSpecService


def build_project_service(session: AsyncSession) -> ProjectService:
    return ProjectService(
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_episode_service(session: AsyncSession) -> EpisodeService:
    return EpisodeService(
        SqlAlchemyEpisodeRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_script_service(session: AsyncSession) -> ScriptService:
    return ScriptService(
        SqlAlchemyScriptRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyEpisodeRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_scene_service(session: AsyncSession) -> SceneService:
    return SceneService(
        SqlAlchemySceneRepository(session),
        SqlAlchemyEpisodeRepository(session),
        SqlAlchemyOutboxWriter(session),
        SqlAlchemyShotRepository(session),
        SqlAlchemyProjectRepository(session),
    )


def build_shot_service(session: AsyncSession) -> ShotService:
    return ShotService(
        SqlAlchemyShotRepository(session),
        SqlAlchemyReworkTaskRepository(session),
        SqlAlchemySceneRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_shot_draft_service(session: AsyncSession) -> ShotDraftService:
    return ShotDraftService(
        SqlAlchemyShotDraftRepository(session),
        SqlAlchemyShotRepository(session),
        SqlAlchemyShotRevisionRepository(session),
        SqlAlchemySceneRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_rework_service(session: AsyncSession) -> ReworkTaskService:
    return ReworkTaskService(
        SqlAlchemyReworkTaskRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_shot_spec_service(session: AsyncSession) -> ShotSpecService:
    return ShotSpecService(
        SqlAlchemyShotSpecRepository(session),
        SqlAlchemyShotRevisionRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )


def build_constraint_pack_service(session: AsyncSession) -> ConstraintPackService:
    return ConstraintPackService(
        SqlAlchemyConstraintPackRepository(session),
        SqlAlchemyShotRepository(session),
        SqlAlchemyProjectRepository(session),
        SqlAlchemyOutboxWriter(session),
    )
