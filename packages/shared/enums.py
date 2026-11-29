"""跨域共享的枚举哨兵（不属于任何业务域的生命周期）。

`NoLifecycleStatus` 描述「这条记录没有领域状态机」这一信封事实，不是项目域
私有概念。放在 ``packages/shared`` 后，生产/预算/QC 域不必为了一个哨兵去
导入 ``project_planning.domain.enums``——那正是平台例外被撑大的原因之一。
"""

from __future__ import annotations

from enum import Enum


class NoLifecycleStatus(str, Enum):
    """信封占位哨兵（status_layers.yaml envelope_only_sentinel）。

    用于没有领域生命周期的追加式/不可变记录（如 BudgetLedger / GateDecision /
    GenerationSpec），让 `status` 列保持 NOT NULL，同时明确「没有状态机」。
    """

    NO_LIFECYCLE = "NO_LIFECYCLE"


__all__ = ["NoLifecycleStatus"]
