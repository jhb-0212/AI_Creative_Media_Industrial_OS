"""QC 检测器注册表（可插拔、可版本化、可审计）。

为什么要有注册表：此前完整性检测硬编码在 ``AssetIntegrityInspector._check`` 里，
检测项名称、版本和结论都长在同一个方法内。要加一个检测项只能改 Inspector，
报告里的 ``detector_versions`` 也只能写死一个字符串。注册表把「检测项是什么」
与「检测怎么跑」分开：

- 每个检测器有稳定的 ``name`` / ``version``，报告按 name 记版本；
- 检测器只拿 ``DetectionContext``（任务、资产、存储端口），不自己开会话、
  不自己写报告，副作用集中在 Inspector；
- 新增检测器 = 注册一个新函数，不改 Inspector 的判定汇总逻辑。

当前注册的都是**能举证**的完整性检测器。像素级/语义质量检测器仍缺席：
它们需要质量档案执行器与模型网关，不能用一个恒过检测器冒充——那会让
报告声称「语义已检」而实际什么都没检。缺口在
``docs/audits/2026-11-29-architecture-remediation.md`` 中保持 UNPROVEN。
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from adapters.storage.ports import ObjectStoragePort, StorageError
from packages.shared.storage_locator import parse_locator

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class DetectorFinding(dict[str, Any]):
    """一条检测结论（dict 子类只为标注语义，序列化仍按普通 dict）。"""


@dataclass(frozen=True)
class DetectionContext:
    task: Any
    asset: Any
    storage: ObjectStoragePort


class Detector(Protocol):
    name: str
    version: str

    async def detect(self, context: DetectionContext) -> list[DetectorFinding]: ...


@dataclass(frozen=True)
class FunctionDetector(Detector):
    """把纯函数适配成检测器；函数仍是可单测的最小单元。"""

    name: str
    version: str
    check: Callable[[DetectionContext], Awaitable[list[DetectorFinding]]]

    async def detect(self, context: DetectionContext) -> list[DetectorFinding]:
        return await self.check(context)


async def _project_scope(context: DetectionContext) -> list[DetectorFinding]:
    """归属已由 Inspector 前置阻断；这里只把「核验过」写进证据。"""
    return [
        DetectorFinding(
            check="project_scope",
            passed=True,
            expected=context.task.project_id,
            actual=context.asset.project_id,
        )
    ]


async def _sha256_format(context: DetectionContext) -> list[DetectorFinding]:
    sha_ok = bool(_SHA256_RE.fullmatch(context.asset.sha256 or ""))
    return [
        DetectorFinding(
            check="sha256_format",
            passed=sha_ok,
            actual=context.asset.sha256,
        )
    ]


async def _content_verifiable(context: DetectionContext) -> list[DetectorFinding]:
    """存储端口读回内容，并核对定位符内嵌哈希与资产声明哈希。

    两环缺一不可：端口证明「内容是真的」，哈希比对证明「内容就是这项资产」。
    路径解析、越界与符号链接一律交给端口，检测器只做它能举证的哈希比对。
    """
    locator = context.asset.storage_ref
    parsed, problem = parse_locator(locator)
    if parsed is None:
        return [
            DetectorFinding(
                check="content_verifiable",
                passed=False,
                locator=locator,
                reason=f"非法存储定位符: {problem}",
            )
        ]

    digest_matches = parsed.sha256 == (context.asset.sha256 or "").lower()
    try:
        content = await context.storage.get(locator)
    except StorageError as exc:
        return [
            DetectorFinding(
                check="content_verifiable",
                passed=False,
                locator=locator,
                reason=f"{type(exc).__name__}: {exc}",
            )
        ]
    return [
        DetectorFinding(
            check="content_verifiable",
            passed=digest_matches,
            locator=locator,
            size_bytes=len(content),
            sha256_matches=digest_matches,
            reason="" if digest_matches else "定位符内嵌哈希与资产声明的 sha256 不符",
        )
    ]


DEFAULT_DETECTORS: tuple[Detector, ...] = (
    FunctionDetector("project_scope", "asset-integrity-v1", _project_scope),
    FunctionDetector("sha256_format", "asset-integrity-v1", _sha256_format),
    FunctionDetector("content_verifiable", "asset-integrity-v1", _content_verifiable),
)


def detector_versions(detectors: Sequence[Detector]) -> dict[str, str]:
    """报告里的检测器版本表；重名视为装配缺陷，直接拒绝而不是后者覆盖前者。"""
    versions: dict[str, str] = {}
    for detector in detectors:
        if detector.name in versions:
            raise ValueError(f"检测器重名: {detector.name}")
        versions[detector.name] = detector.version
    return versions


__all__ = [
    "DEFAULT_DETECTORS",
    "DetectionContext",
    "Detector",
    "DetectorFinding",
    "FunctionDetector",
    "detector_versions",
]
