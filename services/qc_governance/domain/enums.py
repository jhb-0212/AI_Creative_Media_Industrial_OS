"""质检治理领域枚举（状态机跟对象走，R16/F2 收口）。"""

from __future__ import annotations

from enum import Enum


class QCTaskStatus(str, Enum):
    """QC 待检任务的生命周期（Phase 3，生成终态入队）。"""

    QUEUED = "QUEUED"  # 待检：已入队，等待 QC Worker 领取
    RUNNING = "RUNNING"  # 检测中：由 QC.TASK.PROCESS 的租约持有者推进
    PASSED = "PASSED"  # 检测通过（终态）
    REJECTED = "REJECTED"  # 检测不通过（终态）


__all__ = ["QCTaskStatus"]
