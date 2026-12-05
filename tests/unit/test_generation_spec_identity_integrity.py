"""GenerationSpec 的身份完整性与持久化重建（ADR-R47 P0-1 / P0-2）。

三条判据，任何一条被放宽都会让「冻结规格」失去意义：

1. **内容版本进身份域**：结构版本不同的同内容规格必须是两份不同规格；而 v1
   的哈希前缀必须与历史常量逐字节相同，否则存量规格会在升级后集体「被篡改」。
2. **持久化重建保留原摘要**：从库读回的行带着写入时的摘要，那是篡改判定的
   基准。构造时重算覆盖它，比对就退化成「刚算出来的值和自己比」。
3. **两列各算各的**：``spec_sha256`` 覆盖身份域、``prompt_sha256`` 覆盖正文。
   只比一列会漏掉另一类篡改。

本文件是纯单元测试：不连库，只证明领域层的行为。库到解析器的链路由
``tests/integration/test_generation_spec_resolver_pg.py`` 用真实 PostgreSQL 证明。
"""

from __future__ import annotations

import dataclasses
import hashlib

import pytest

from packages.errors.error_codes import DomainError
from services.production_planning.domain.generation_spec import (
    SPEC_SCHEMA_VERSION,
    GenerationSpec,
    ShotSpecFacts,
    canonical_bytes,
    compute_spec_sha256,
    derive_spec,
)

_TENANT = "01e4b666-b0dd-41ca-b4d4-32641f947fd9"


def _shot(**overrides: object) -> ShotSpecFacts:
    base: dict[str, object] = {
        "entity_id": "shot-spec-1",
        "project_id": "proj-1",
        "shot_revision_id": "rev-1",
        "aspect_ratio": "16:9",
        "camera_path": "从左后方向右前方推进",
        "subject_paths": "主角居中行进",
        "shot_size_changes": "中景转近景",
        "locked_dimensions": "camera,subject",
        "status": "LOCKED",
    }
    base.update(overrides)
    return ShotSpecFacts(**base)  # type: ignore[arg-type]


def _derive(**overrides: object) -> GenerationSpec:
    params: dict[str, object] = {
        "shot_spec": _shot(),
        "tenant_id": _TENANT,
        "created_by": "director",
        "project_id": "proj-1",
        "production_route_ref": "route-1",
        "constraint_snapshot_id": "snap-1",
        "model_adapter_ref": "vendor/model-x",
        "provider": "vendor",
        "media_type": "image/png",
        "generation_parameters": {"seed": 42},
    }
    params.update(overrides)
    return derive_spec(**params)  # type: ignore[arg-type]


def _persisted_fields(spec: GenerationSpec) -> dict[str, object]:
    """把领域对象摊成 rehydrate 的入参（与 ORM 行一一对应的字段集合）。"""
    return dataclasses.asdict(spec)


# --------------------------------------------------------------------------- #
# 1. 内容版本
# --------------------------------------------------------------------------- #


def test_v1_hash_prefix_is_backward_compatible() -> None:
    """v1 的域前缀必须与历史常量逐字节相同。

    否则升级后库里每一份规格都会被判成 ``spec-tampered``——那是「修了版本语义，
    顺手否定了所有存量摘要」的典型事故，且症状会表现为「安全校验通过，业务全挂」。
    """
    spec = _derive()
    payload = spec.identity_payload()
    legacy = hashlib.sha256(
        b"afs:generation-spec:v1"
        + b"\n"
        + _TENANT.encode("utf-8")
        + b"\n"
        + canonical_bytes(payload)
    ).hexdigest()
    assert compute_spec_sha256(_TENANT, payload) == legacy
    assert spec.spec_schema_version == SPEC_SCHEMA_VERSION == 1


def test_content_version_participates_in_identity() -> None:
    """同内容、不同内容版本 = 两份不同规格。"""
    payload = _derive().identity_payload()
    v1 = compute_spec_sha256(_TENANT, payload, spec_schema_version=1)
    v2 = compute_spec_sha256(_TENANT, payload, spec_schema_version=2)
    assert v1 != v2


def test_content_version_below_one_is_rejected() -> None:
    fields = _persisted_fields(_derive())
    fields["spec_schema_version"] = 0
    with pytest.raises(DomainError) as excinfo:
        GenerationSpec.rehydrate(**fields)
    assert "spec_schema_version" in str(excinfo.value)


def test_content_version_is_not_part_of_identity_payload() -> None:
    """版本进哈希前缀，不进 payload 键集合。

    进了 payload 会让「同内容不同版本」看起来像「不同内容」，按内容比对的
    语义（``add_spec_reusing`` 的复用判据）就说不清了。
    """
    assert "spec_schema_version" not in _derive().identity_payload()


# --------------------------------------------------------------------------- #
# 2. 持久化重建
# --------------------------------------------------------------------------- #


def test_rehydrate_preserves_persisted_hashes() -> None:
    original = _derive()
    fields = _persisted_fields(original)
    fields["prompt_text"] = "被篡改过的正文。"
    rebuilt = GenerationSpec.rehydrate(**fields)
    assert rebuilt.spec_sha256 == original.spec_sha256
    assert rebuilt.prompt_sha256 == original.prompt_sha256
    assert rebuilt.generation_spec_id == original.generation_spec_id


def test_direct_construction_still_rejects_content_id_mismatch() -> None:
    """新建路径必须继续「以内容反推 id」——这是为什么重建需要单独入口。"""
    fields = _persisted_fields(_derive())
    fields["prompt_text"] = "被篡改过的正文。"
    with pytest.raises(DomainError) as excinfo:
        GenerationSpec(**fields)  # type: ignore[arg-type]
    assert "generation_spec_id 与内容摘要不一致" in str(excinfo.value)


def test_rehydrate_rejects_missing_or_malformed_hashes() -> None:
    for column in ("spec_sha256", "prompt_sha256"):
        for bad in ("", "not-a-hex", "a" * 63):
            fields = _persisted_fields(_derive())
            fields[column] = bad
            with pytest.raises(DomainError) as excinfo:
                GenerationSpec.rehydrate(**fields)
            assert column in str(excinfo.value)


def test_rehydrate_requires_identity_single_value() -> None:
    fields = _persisted_fields(_derive())
    fields["entity_id"] = "gs1_另一个身份"
    with pytest.raises(DomainError) as excinfo:
        GenerationSpec.rehydrate(**fields)
    assert "身份单值" in str(excinfo.value)


def test_fresh_spec_verifies_clean() -> None:
    """新建的规格自洽：两列摘要都必须通过复核。"""
    assert _derive().verify_content_hashes() == []


# --------------------------------------------------------------------------- #
# 3. 双哈希校验
# --------------------------------------------------------------------------- #


def test_body_tamper_is_detected_on_both_columns() -> None:
    fields = _persisted_fields(_derive())
    fields["prompt_text"] = "被替换的正文。"
    tampered = GenerationSpec.rehydrate(**fields)
    # 正文进身份域，所以两列都对不上：只比一列会漏掉另一列的证据。
    assert set(tampered.verify_content_hashes()) == {"spec_sha256", "prompt_sha256"}


def test_identity_field_tamper_is_detected() -> None:
    """改一个入域字段（模型标识）而保留摘要：身份域摘要必须对不上。"""
    fields = _persisted_fields(_derive())
    fields["model_id"] = "vendor/other-model"
    tampered = GenerationSpec.rehydrate(**fields)
    assert tampered.verify_content_hashes() == ["spec_sha256"]


def test_summary_column_tamper_is_detected() -> None:
    fields = _persisted_fields(_derive())
    fields["spec_sha256"] = "0" * 64
    tampered = GenerationSpec.rehydrate(**fields)
    assert tampered.verify_content_hashes() == ["spec_sha256"]


def test_prompt_summary_column_tamper_is_detected() -> None:
    fields = _persisted_fields(_derive())
    fields["prompt_sha256"] = "0" * 64
    tampered = GenerationSpec.rehydrate(**fields)
    assert tampered.verify_content_hashes() == ["prompt_sha256"]


def test_rehydration_round_trip_preserves_execution_input() -> None:
    """写入 → 读回（进程重启/重新领取）后，执行输入必须逐字段不变。

    冻结的价值就在这里：重试不是「再派生一次」，而是「读回同一份」。
    """
    original = _derive()
    rebuilt = GenerationSpec.rehydrate(**_persisted_fields(original))

    assert rebuilt.identity_payload() == original.identity_payload()
    assert rebuilt.generation_parameters == original.generation_parameters
    assert rebuilt.prompt_text == original.prompt_text
    assert rebuilt.media_type == original.media_type
    assert rebuilt.size == original.size
    assert rebuilt.model_id == original.model_id
    assert rebuilt.verify_content_hashes() == []
