"""Gate 生命周期投影与发布准入（ADR-R49 §2）。

本服务只读，不写任何表。它把 `gate_decisions` 的历史投影成 Gate 当前状态，
再按 `contracts/gates/release_gates.yaml` 判断某个发布 profile 是否可放行。

边界
----
- 不创建 ``GateInstance`` 表：Gate 状态是决策历史的投影，不是第二份可变事实源。
- 不把「具备 GateDecision 写入权限」当成「可以发布」：发布准入只看必需 gate
  的最新决策是否 APPROVED，并把缺失/被拒的 gate 全部列出。
- 交付 Manifest 能力尚未实现时，本服务是**唯一**应被未来发布入口调用的准入
  判定；在那之前不得在任何文档/响应中声称「发布已被 Gate 拦截」。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packages.errors.error_codes import DomainError, ErrorRegistry
from packages.shared.yaml_strict import load_yaml_file
from services.qc_governance.domain.gate_decision import GateDecision
from services.qc_governance.domain.gate_lifecycle import GateLifecycle, project_gate

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GATE_CATALOG = _REPO_ROOT / "contracts" / "gates" / "release_gates.yaml"


@dataclass(frozen=True)
class GateReadiness:
    """一次发布准入判定的结果（可序列化、可测试、不依赖会话）。"""

    project_id: str
    profile: str
    ready: bool
    gates: tuple[GateLifecycle, ...]
    blocking_gate_keys: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "profile": self.profile,
            "ready": self.ready,
            "blocking_gate_keys": list(self.blocking_gate_keys),
            "gates": [gate.to_dict() for gate in self.gates],
        }


def _load_profiles(path: Path | None = None) -> dict[str, tuple[str, ...]]:
    data = load_yaml_file(path or DEFAULT_GATE_CATALOG)
    if not isinstance(data, dict):
        raise ValueError(f"Gate 目录必须是映射: {path or DEFAULT_GATE_CATALOG}")
    profiles: dict[str, tuple[str, ...]] = {}
    for name, payload in (data.get("profiles") or {}).items():
        required = payload.get("required") if isinstance(payload, dict) else None
        if not isinstance(required, list) or not required:
            raise ValueError(f"Gate profile {name!r} 的 required 必须是非空列表")
        keys = tuple(str(item).strip() for item in required)
        if any(not key for key in keys):
            raise ValueError(f"Gate profile {name!r} 含空 gate_key")
        if len(set(keys)) != len(keys):
            raise ValueError(f"Gate profile {name!r} 重复声明 gate_key")
        profiles[str(name)] = keys
    if not profiles:
        raise ValueError("Gate 目录没有任何 profile")
    return profiles


class GateReadinessService:
    def __init__(self, repository: Any, catalog: dict[str, tuple[str, ...]] | None = None) -> None:
        self._repository = repository
        self._profiles = catalog or _load_profiles()

    @property
    def profiles(self) -> tuple[str, ...]:
        return tuple(sorted(self._profiles))

    async def project_gates(self, project_id: str) -> dict[str, GateLifecycle]:
        """投影该项目下出现过的全部 gate_key（不含目录中未出现的）。"""
        decisions: list[GateDecision] = await self._repository.list_by_project(project_id)
        grouped: dict[str, list[GateDecision]] = {}
        for decision in decisions:
            grouped.setdefault(decision.gate_key, []).append(decision)
        return {key: project_gate(key, rows) for key, rows in grouped.items()}

    async def evaluate(self, project_id: str, profile: str) -> GateReadiness:
        if profile not in self._profiles:
            raise DomainError(
                ErrorRegistry.VALIDATION_ERROR,
                detail=f"未知发布 profile {profile!r}；已登记: {sorted(self._profiles)}",
            )
        required = self._profiles[profile]
        decisions: list[GateDecision] = await self._repository.list_by_project(project_id)
        grouped: dict[str, list[GateDecision]] = {}
        for decision in decisions:
            grouped.setdefault(decision.gate_key, []).append(decision)
        gates = tuple(
            project_gate(key, grouped.get(key, []))
            for key in required
        )
        blocking = tuple(gate.gate_key for gate in gates if not gate.approved)
        return GateReadiness(
            project_id=project_id,
            profile=profile,
            ready=not blocking,
            gates=gates,
            blocking_gate_keys=blocking,
        )

    async def assert_release_ready(self, project_id: str, profile: str) -> GateReadiness:
        """发布入口必须调用的 fail-closed 判定。

        失败文案必须列出**每一个**未满足的 gate，而不是只报第一个；否则每次修完
        一个 gate 才会看到下一个，发布准入退化成猜谜。
        """
        readiness = await self.evaluate(project_id, profile)
        if readiness.ready:
            return readiness
        detail = "release-gate-blocked: " + ", ".join(
            f"{gate.gate_key}={gate.status}" for gate in readiness.gates if not gate.approved
        )
        raise DomainError(ErrorRegistry.STATE_TRANSITION_DENIED, detail=detail)


__all__ = [
    "DEFAULT_GATE_CATALOG",
    "GateReadiness",
    "GateReadinessService",
]
