"""production_planning 域 ORM 模型（自有 schema + 自有角色，DATA-1）。

为什么单独一个域（而不是继续挂在 project_planning）
----------------------------------------------------
生产路线与生成任务有自己的证据链：路线选择记录一旦 VERIFIED 就是「当时为什么
选这条路」的证据，生成任务记录是「谁在什么约束下生成了什么」的证据。它们与
剧本/镜头/规格的 DML 面不同（后者的核心是乐观锁状态推进），混在同一 schema
会得到一个「什么都能改」的宽角色，而收窄权限必须先在物理上分开。

域边界由**角色**执行，不只是目录约定：``production_planning_role`` 没有账本与
Gate 决策的任何权限，也没有 asset_service 的写权限——越界写是 permission
denied，不是代码评审的意见。

表结构严格对齐 C.3.1 信封列（EntityMixin）+ 领域聚合根字段；迁移
``a0b1c2d3e4f5`` 是本文件的 DDL 事实源，二者由 ``alembic check`` 保证无漂移。
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from packages.shared.database import Base
from packages.shared.enums import NoLifecycleStatus
from packages.shared.orm import EntityMixin, project_tenant_fk
from packages.shared.status_constraint import status_check
from packages.shared.storage_locator import sql_locator_check
from services.production_planning.domain.enums import (
    ArtifactManifestStatus,
    GenerationTaskStatus,
    ProductionRouteStatus,
)

SCHEMA_NAME = "production_planning"


class ProductionRouteModel(Base, EntityMixin):
    """production_routes：路线选择记录（VERIFIED 出生，REVOKED 终态）。"""

    __tablename__ = "production_routes"
    __table_args__ = (
        UniqueConstraint("project_id", "entity_id", name="uq_production_routes_entity_project"),
        # 归属外键：本表此前对 projects **一条外键都没有**。路线选择是
        # 「当时为什么选这条路」的证据，指向幻影项目的证据链不成立。
        project_tenant_fk("production_routes"),
        Index("ix_production_planning_production_routes_project_id", "project_id"),
        Index("ix_production_planning_production_routes_tenant_id", "tenant_id"),
        status_check((s.value for s in ProductionRouteStatus), table="production_routes"),
        {"schema": SCHEMA_NAME},
    )

    route_id: Mapped[str] = mapped_column(String(64), nullable=False)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    route_type: Mapped[str] = mapped_column(String(32), nullable=False)
    capability_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    basis_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    # 任务创建时冻结的质量策略来源（C4）。空串表示该路线尚未绑定，
    # 创建准入须拒绝——判定在运行时服务层，列本身只保证事实有处可落。
    quality_profile_version: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )


class GenerationTaskModel(Base, EntityMixin):
    """generation_tasks：生成任务记录（REQUESTED→SUCCEEDED/FAILED）。"""

    __tablename__ = "generation_tasks"
    __table_args__ = (
        UniqueConstraint("project_id", "entity_id", name="uq_generation_tasks_entity_project"),
        # 产物清单与登记回执的复合外键目标：跨任务/跨租户伪造登记依据必须被拒。
        # 约束名由迁移 e1f2a3b4c5d6 建立，这里同步声明，避免 alembic check 漂移。
        UniqueConstraint(
            "generation_task_id",
            "project_id",
            "tenant_id",
            name="uq_generation_tasks_task_project_tenant",
        ),
        # 归属外键：本表此前对 projects **一条外键都没有**。生成任务是
        # 「谁在什么约束下生成了什么」的证据，其 project_id 必须指向真实项目。
        project_tenant_fk("generation_tasks"),
        Index("ix_production_planning_generation_tasks_project_id", "project_id"),
        Index("ix_production_planning_generation_tasks_tenant_id", "tenant_id"),
        # 任务侧绑定等式（ADR-R47 §3）：内联任务不得带规格引用；规格任务必须
        # 恰好指向 ``genspec:<id>``。让「引用与正文」在库层不可能各说各话。
        CheckConstraint(
            "(prompt_ref LIKE 'inline:%' AND generation_spec_id IS NULL) "
            "OR (generation_spec_id IS NOT NULL AND prompt_ref = 'genspec:' || generation_spec_id)",
            name="ck_generation_tasks_prompt_ref_spec_binding",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "generation_spec_id"],
            [
                f"{SCHEMA_NAME}.generation_specs.tenant_id",
                f"{SCHEMA_NAME}.generation_specs.generation_spec_id",
            ],
            name="fk_generation_tasks_generation_spec",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_production_planning_generation_tasks_generation_spec_id",
            "generation_spec_id",
        ),
        status_check((s.value for s in GenerationTaskStatus), table="generation_tasks"),
        {"schema": SCHEMA_NAME},
    )

    generation_task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shot_revision_id: Mapped[str] = mapped_column(String(64), nullable=False)
    production_route_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    model_adapter_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    constraint_snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    budget_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    # 生成输入快照引用（ADR-R47）：生产路径只存 ``genspec:<id>``，内联联调存
    # ``inline:`` 且此列为 NULL。两者互斥由下面的 CHECK 在库层保证。
    generation_spec_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 租约：领取者、到期时间、领取次数（Phase 2，GENERATION.PROCESS）。
    lease_owner: Mapped[str] = mapped_column(String(128), nullable=False, server_default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # 产物引用（Phase 3 后续）：成功任务把产物与质量标准版本落库，
    # QC 入队与「成功但漏入队」的对账扫描都以这两列为唯一依据。
    asset_version_id: Mapped[str] = mapped_column(String(64), nullable=False, server_default="")
    quality_profile_version: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )
    # 组织归属：入队时随事实下传给 QC，用于在 Worker 侧建立组织上下文。
    # 为什么不从 ``projects`` 现查：该表的 RLS 要求组织上下文，而 Worker 没有
    # ``current_organization_id``——查不到正是「没有组织」，两者会混成一件事。
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class GenerationSpecModel(Base, EntityMixin):
    """generation_specs：生成输入快照（写入即冻结，无 UPDATE 路径）。

    身份由内容决定：``generation_spec_id`` 与 ``spec_sha256`` 都在领域层算好，
    库层只保证「同一租户内 id 唯一」「状态只能是哨兵」「尺寸/画幅形态可控」。
    为什么不把哈希表达式也写进 CHECK：规范 JSON 的键序/换行归一在 SQL 里没有
    等价实现，库层复制一份算法只会得到两套互不承认的事实。
    """

    __tablename__ = "generation_specs"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "generation_spec_id",
            name="uq_generation_specs_spec_tenant",
        ),
        UniqueConstraint("project_id", "entity_id", name="uq_generation_specs_entity_project"),
        project_tenant_fk("generation_specs"),
        Index("ix_production_planning_generation_specs_project_id", "project_id"),
        Index("ix_production_planning_generation_specs_tenant_id", "tenant_id"),
        Index("ix_production_planning_generation_specs_shot_spec_id", "shot_spec_id"),
        CheckConstraint(
            "size ~ '^[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$'",
            name="ck_generation_specs_size_shape",
        ),
        CheckConstraint(
            "aspect_ratio ~ '^[1-9][0-9]{0,2}:[1-9][0-9]{0,2}$'",
            name="ck_generation_specs_aspect_shape",
        ),
        CheckConstraint(
            "media_type IN ('audio/wav', 'image/jpeg', 'image/png', 'image/webp', "
            "'video/mp4', 'video/webm')",
            name="ck_generation_specs_media_type",
        ),
        CheckConstraint(
            "spec_schema_version >= 1",
            name="ck_generation_specs_spec_schema_version_positive",
        ),
        status_check((s.value for s in NoLifecycleStatus), table="generation_specs"),
        {"schema": SCHEMA_NAME},
    )

    generation_spec_id: Mapped[str] = mapped_column(String(64), nullable=False)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shot_revision_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shot_spec_id: Mapped[str] = mapped_column(String(64), nullable=False)
    production_route_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    constraint_snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    template_version: Mapped[str] = mapped_column(String(64), nullable=False)
    derivation_version: Mapped[str] = mapped_column(String(64), nullable=False)
    size_policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    size_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str] = mapped_column(String(128), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    generation_parameters: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    negative_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(32), nullable=False)
    # 内容结构版本：与信封 schema_version（全局 205）刻意分开。前者说明「这份
    # 规格的字段怎么解释」，后者说明「信封列怎么解释」；合并成一个字段就会让
    # Worker 用 205 去比内容版本，进而拒绝数据库里的每一份规格（ADR-R47 P0-1）。
    spec_schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    spec_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class ArtifactManifestModel(Base, EntityMixin):
    """artifact_manifests：产物写入意图（ADR-R42 T0/T1）。

    这条记录是崩溃恢复的权威依据：T0 提交后即使进程立即退出，也能按
    PREPARED 记录重试对象写入，而不必重新调用模型。``locator`` 与
    ``sha256`` 的绑定由数据库 CHECK 保证（与 asset_versions 同源）。
    """

    __tablename__ = "artifact_manifests"
    __table_args__ = (
        UniqueConstraint(
            "generation_task_id",
            "attempt_id",
            name="uq_artifact_manifests_task_attempt",
        ),
        UniqueConstraint("project_id", "entity_id", name="uq_artifact_manifests_entity_project"),
        project_tenant_fk("artifact_manifests"),
        ForeignKeyConstraint(
            ["generation_task_id", "project_id", "tenant_id"],
            [
                "production_planning.generation_tasks.generation_task_id",
                "production_planning.generation_tasks.project_id",
                "production_planning.generation_tasks.tenant_id",
            ],
            name="fk_artifact_manifests_generation_task",
        ),
        Index("ix_artifact_manifests_project_id", "project_id"),
        Index("ix_production_planning_artifact_manifests_tenant_id", "tenant_id"),
        Index("ix_artifact_manifests_generation_task_id", "generation_task_id"),
        status_check((s.value for s in ArtifactManifestStatus), table="artifact_manifests"),
        CheckConstraint(sql_locator_check("locator"), name="ck_artifact_manifests_locator_sha256"),
        {"schema": SCHEMA_NAME},
    )

    generation_task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False)
    locator: Mapped[str] = mapped_column(String(96), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # PR-G：T0 固化的媒体类型，与 locator 扩展名同源。T1/T2 与 PR-G 恢复都以它
    # 为落盘事实，不再只依赖 T1 事件载荷（事件丢失/篡改时仍可核对）。
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt_id: Mapped[str] = mapped_column(String(64), nullable=False)


__all__ = [
    "SCHEMA_NAME",
    "ArtifactManifestModel",
    "GenerationSpecModel",
    "GenerationTaskModel",
    "ProductionRouteModel",
]
