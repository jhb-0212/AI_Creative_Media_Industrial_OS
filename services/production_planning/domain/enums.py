"""生产规划领域枚举（状态机跟对象走，R16/F2 收口）。

从 ``project_planning.domain.enums`` 迁出：这三个对象的数据表与生命周期都在
``production_planning``，枚举留在项目域会让「状态机跟对象走」只停留在注释里。
契约权威仍是 ``contracts/state_machines/state_machines.yaml``。
"""

from __future__ import annotations

from enum import Enum


class ProductionRouteStatus(str, Enum):
    """生产路线选择记录的生命周期（R16-D3）。"""

    VERIFIED = "VERIFIED"  # 选择生效：路线选择已建立（创建即此态）
    REVOKED = "REVOKED"  # 选择被撤销，终态不可原地复活


class GenerationTaskStatus(str, Enum):
    """生成任务记录的生命周期（R16-D3 / Phase 2 租约 / R42 资产登记 Saga）。"""

    REQUESTED = "REQUESTED"  # 已请求：准入校验通过（创建即此态；也是租约到期退回态）
    RUNNING = "RUNNING"  # 执行中：由 GENERATION.PROCESS 的租约持有者推进
    AWAITING_ASSET_REGISTRATION = (
        "AWAITING_ASSET_REGISTRATION"  # T1 已确认存储并发出登记请求；等待 T3 回执
    )
    SUCCEEDED = "SUCCEEDED"  # 登记成功回执驱动的终态（T3）
    FAILED = "FAILED"  # 执行或登记失败的终态


class ArtifactManifestStatus(str, Enum):
    """产物写入意图的状态（ADR-R42 T0/T1 + PR-G 崩溃恢复）。

    PREPARED 是 T0 落库的写入意图；STORED_VERIFIED 表示对象写入并复核过
    SHA256；ABANDONED 表示该意图已被确认放弃——对象确定不存在且被新 attempt
    取代，或读回内容校验失败不可复用。

    三条约束：
    - STORED_VERIFIED / ABANDONED 都是**终态**（frozen）：恢复只能重试未确认的
      PREPARED，不能把已确认或已放弃的事实改写回未确认；
    - 放弃必须有证据（对象不存在 / 哈希不符），不能因为「不想等了」就丢弃意图；
    - 放弃的意图不删除：它是「我们曾经尝试过这份内容」的事实，删掉等于篡改历史。
    """

    PREPARED = "PREPARED"
    STORED_VERIFIED = "STORED_VERIFIED"
    ABANDONED = "ABANDONED"


__all__ = [
    "ArtifactManifestStatus",
    "GenerationTaskStatus",
    "ProductionRouteStatus",
]
