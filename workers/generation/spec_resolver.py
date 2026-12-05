"""Worker 侧 GenerationSpec 解析器（ADR-R47 §5，P2）。

四步校验，任何一步失败都给出可区分的失败码
----------------------------------------
1. ``prompt_ref`` 等式：任务必须写 ``genspec:<id>``，且 ``generation_spec_id`` 一致；
2. 租户/存在：规格必须存在且属于本任务租户（RLS + 显式比对双保险）；
3. 内容结构版本：``spec_schema_version`` 必须落在支持集内，未知版本 fail-closed，
   不尝试「尽力解读」；
4. 重算两列哈希：``spec_sha256`` 覆盖身份域，``prompt_sha256`` 覆盖正文。

第 3 步比的是**内容版本** ``spec_schema_version``，不是信封 ``schema_version``
（后者恒为全局 205）。两者混比会让库里每一份规格都被判为不支持。

第 4 步刻意在 Worker 重算而不是信数据库：库里的哈希只能证明「写入时算过一次」，
不能证明「现在读到的内容与那份哈希是同一份内容」——后者才是执行依据。两列各
算各的：只比其中一列会漏掉另一类篡改。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from packages.shared.rls import set_session_scope
from services.production_planning.domain.generation_spec import (
    SUPPORTED_SPEC_SCHEMA_VERSIONS,
)
from services.production_planning.repository.sqlalchemy_repos import (
    SqlAlchemyGenerationTaskRepository,
)


class SpecUnresolvableError(Exception):
    """规格无法作为执行依据；``code`` 是稳定的失败码（写进证据前缀）。"""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


@dataclass(frozen=True)
class ResolvedGenerationInput:
    """执行所需的全部输入事实（来自冻结规格，不来自任务行）。

    ``generation_parameters`` 是冻结进规格的生成参数：执行器必须原样带给网关，
    不得在执行阶段补默认值——补默认值等于让「执行输入」偏离「被冻结的输入」，
    而冻结的全部意义就是这两者恒等。
    """

    prompt: str
    media_type: str
    size: str
    model_id: str
    provider: str
    generation_parameters: Mapping[str, Any] = field(default_factory=dict)


class RepositorySpecResolver:
    """从生成域仓储读取规格并校验；短只读事务，读后即释放连接。"""

    def __init__(self, sessionmaker: Any) -> None:
        self._sessionmaker = sessionmaker

    async def __call__(self, task: Any) -> ResolvedGenerationInput:
        """执行器按可调用对象装配（``resolve_input=resolver``）。"""
        return await self.resolve(task)

    async def resolve(self, task: Any) -> ResolvedGenerationInput:
        spec_id = str(getattr(task, "generation_spec_id", "") or "").strip()
        task_prompt_ref = str(getattr(task, "prompt_ref", "") or "")
        if not spec_id or task_prompt_ref != f"genspec:{spec_id}":
            raise SpecUnresolvableError(
                "spec-unresolvable",
                f"任务 {getattr(task, 'entity_id', '?')} 的 prompt_ref 与 generation_spec_id 不成等式",
            )

        async with self._sessionmaker() as session:
            # 租户 + 组织两个维度必须一起注入（ADR-R24）：规格策略用的是
            # 「租户谓词 + 父项目 EXISTS」，而父项目行本身受组织谓词约束。
            # 只注入租户时，带 organization_id 的项目在子查询里不可见，EXISTS
            # 恒假——症状是「规格明明存在却 spec-missing」，且只在组织租户下出现。
            await set_session_scope(
                session,
                tenant_id=task.tenant_id,
                organization_id=getattr(task, "organization_id", None),
            )
            repository = SqlAlchemyGenerationTaskRepository(session)
            spec = await repository.get_spec(spec_id)
            if spec is None:
                raise SpecUnresolvableError("spec-missing", f"规格 {spec_id} 不存在或不属于本租户")
            if spec.tenant_id != task.tenant_id:
                raise SpecUnresolvableError(
                    "spec-foreign-tenant", f"规格 {spec_id} 的租户与任务不一致"
                )
            if spec.spec_schema_version not in SUPPORTED_SPEC_SCHEMA_VERSIONS:
                raise SpecUnresolvableError(
                    "spec-schema-version-unsupported",
                    f"规格 {spec_id} 的内容版本 spec_schema_version="
                    f"{spec.spec_schema_version} 不在支持集 "
                    f"{sorted(SUPPORTED_SPEC_SCHEMA_VERSIONS)}",
                )
            if spec.project_id != getattr(
                task, "project_id", ""
            ) or spec.shot_revision_id != getattr(task, "shot_revision_id", ""):
                raise SpecUnresolvableError(
                    "spec-mismatch",
                    f"规格 {spec_id} 绑定 {spec.project_id}/{spec.shot_revision_id}，"
                    f"任务为 {getattr(task, 'project_id', '?')}/{getattr(task, 'shot_revision_id', '?')}",
                )

            # 两列各算各的：spec_sha256 覆盖身份域（任一入域字段被改都会变），
            # prompt_sha256 覆盖正文。只比其中一列会漏掉另一类篡改。
            mismatched = spec.verify_content_hashes()
            if mismatched:
                raise SpecUnresolvableError(
                    "spec-tampered",
                    f"规格 {spec_id} 重算摘要与登记值不一致（列: {', '.join(mismatched)}）",
                )

            # 第 5 步（提案 §5 的失败码表）：执行前复核 ShotSpec 仍 LOCKED 且仍是
            # 规格绑定的那一份。创建时已校验过，但规格冻结后 ShotSpec 仍可能被
            # 治理流程改动；Worker 不重新派生，只确认「依据仍然成立」。
            facts = await repository.get_shot_spec_for_revision(
                project_id=spec.project_id,
                shot_revision_id=spec.shot_revision_id,
                tenant_id=task.tenant_id,
                shot_spec_id=spec.shot_spec_id,
            )
            if facts is None:
                raise SpecUnresolvableError(
                    "spec-shot-spec-mismatch",
                    f"规格 {spec_id} 绑定的 ShotSpec {spec.shot_spec_id} 已不存在",
                )
            if facts.status != "LOCKED":
                raise SpecUnresolvableError(
                    "spec-shot-spec-unlocked",
                    f"ShotSpec {facts.entity_id} 当前为 {facts.status}，不再是 LOCKED",
                )
            if (
                facts.entity_id != spec.shot_spec_id
                or facts.shot_revision_id != spec.shot_revision_id
            ):
                raise SpecUnresolvableError(
                    "spec-shot-spec-mismatch",
                    f"ShotSpec {facts.entity_id} 与规格 {spec_id} 的绑定不一致",
                )
            return ResolvedGenerationInput(
                prompt=spec.prompt_text,
                media_type=spec.media_type,
                size=spec.size,
                model_id=spec.model_id,
                provider=spec.provider,
                generation_parameters=dict(spec.generation_parameters),
            )


__all__ = [
    "RepositorySpecResolver",
    "ResolvedGenerationInput",
    "SpecUnresolvableError",
]
