"""兼容入口：状态推进内核已下沉到 ``packages/shared/transition.py``。

单一事实源在 shared；本文件不复制任何实现，只保留历史导入路径。
新增代码请直接导入 ``packages.shared.transition``。
"""

from __future__ import annotations

from packages.shared.transition import (
    ConflictPolicy,
    OutboxRecorder,
    StatusRepository,
    VersionedStatusEntity,
    advance_status,
    save_versioned_entity,
)

__all__ = [
    "ConflictPolicy",
    "OutboxRecorder",
    "StatusRepository",
    "VersionedStatusEntity",
    "advance_status",
    "save_versioned_entity",
]
