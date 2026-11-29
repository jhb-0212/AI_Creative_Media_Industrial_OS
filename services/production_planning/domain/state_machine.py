"""生产规划领域状态机（状态机跟对象走，F2 收口）。

从 ``project_planning.domain.state_machine`` 迁出：ProductionRoute / GenerationTask /
ArtifactManifest 的边表与对象同域。契约权威仍是
``contracts/state_machines/state_machines.yaml``。
"""

from __future__ import annotations

from packages.shared.lifecycle import Lifecycle, Transition
from services.production_planning.domain.enums import (
    ArtifactManifestStatus,
    GenerationTaskStatus,
    ProductionRouteStatus,
)

PRODUCTION_ROUTE_SELECT_ACTION = "PRODUCTION.ROUTE.SELECT"
GENERATION_REQUEST_ACTION = "GENERATION.REQUEST"
GENERATION_PROCESS_ACTION = "GENERATION.PROCESS"

PRODUCTION_ROUTE_TRANSITIONS: tuple[Transition[ProductionRouteStatus], ...] = (
    Transition(
        ProductionRouteStatus.VERIFIED,
        ProductionRouteStatus.REVOKED,
        PRODUCTION_ROUTE_SELECT_ACTION,
    ),
)

PRODUCTION_ROUTE_LIFECYCLE = Lifecycle(
    object_name="ProductionRoute",
    states=tuple(ProductionRouteStatus),
    edges=PRODUCTION_ROUTE_TRANSITIONS,
    initial_states=(ProductionRouteStatus.VERIFIED,),
    frozen_states=(),
)

PRODUCTION_ROUTE_ALLOWED_TRANSITIONS: dict[
    ProductionRouteStatus, frozenset[ProductionRouteStatus]
] = PRODUCTION_ROUTE_LIFECYCLE.allowed_transitions()

# T3 的 owner 是事件名，不是已实现 action：成功终态必须由资产域登记回执证明，
# 不能借 GENERATION.PROCESS 占位（那等于声明 Worker 可自报成功）。这两条边的
# 入口债务登记在 state_machine_gaps.yaml，事件处理器落地时解除。
ASSET_REGISTRATION_COMPLETED_EVENT = "ASSET_REGISTRATION_COMPLETED"
ASSET_REGISTRATION_REJECTED_EVENT = "ASSET_REGISTRATION_REJECTED"

GENERATION_TASK_TRANSITIONS: tuple[Transition[GenerationTaskStatus], ...] = (
    # --- Phase 2：异步租约边，全部归 GENERATION.PROCESS ---
    # REQUESTED → RUNNING：Worker 持租约领取；RUNNING → AWAITING_ASSET_REGISTRATION：
    # T1 确认对象已存储并发出登记请求；RUNNING → REQUESTED：租约到期退回。
    Transition(
        GenerationTaskStatus.REQUESTED,
        GenerationTaskStatus.RUNNING,
        GENERATION_PROCESS_ACTION,
    ),
    Transition(
        GenerationTaskStatus.RUNNING,
        GenerationTaskStatus.AWAITING_ASSET_REGISTRATION,
        GENERATION_PROCESS_ACTION,
    ),
    # --- R42 T3：登记回执驱动，owner 是事件名而非 Worker action ---
    Transition(
        GenerationTaskStatus.AWAITING_ASSET_REGISTRATION,
        GenerationTaskStatus.SUCCEEDED,
        ASSET_REGISTRATION_COMPLETED_EVENT,
    ),
    Transition(
        GenerationTaskStatus.AWAITING_ASSET_REGISTRATION,
        GenerationTaskStatus.FAILED,
        ASSET_REGISTRATION_REJECTED_EVENT,
    ),
    Transition(
        GenerationTaskStatus.RUNNING,
        GenerationTaskStatus.FAILED,
        GENERATION_PROCESS_ACTION,
    ),
    Transition(
        GenerationTaskStatus.RUNNING,
        GenerationTaskStatus.REQUESTED,
        GENERATION_PROCESS_ACTION,
    ),
)

GENERATION_TASK_LIFECYCLE = Lifecycle(
    object_name="GenerationTask",
    states=tuple(GenerationTaskStatus),
    edges=GENERATION_TASK_TRANSITIONS,
    initial_states=(GenerationTaskStatus.REQUESTED,),
    frozen_states=(),
)

# R42 T1 + PR-G：产物意图的确认边与放弃边。二者都归 GENERATION.PROCESS
# （对象存储写入/核对由持有租约的 Generation Worker 完成）。
#   PREPARED → STORED_VERIFIED：对象写入并复核 SHA256 后确认落盘；
#   PREPARED → ABANDONED：对象确定不存在/内容不可复用，意图被放弃（有新 attempt 取代）。
# 后两态都冻结：恢复只重试 PREPARED，不得回改写已确认或已放弃的事实。
ARTIFACT_MANIFEST_TRANSITIONS: tuple[Transition[ArtifactManifestStatus], ...] = (
    Transition(
        ArtifactManifestStatus.PREPARED,
        ArtifactManifestStatus.STORED_VERIFIED,
        GENERATION_PROCESS_ACTION,
    ),
    Transition(
        ArtifactManifestStatus.PREPARED,
        ArtifactManifestStatus.ABANDONED,
        GENERATION_PROCESS_ACTION,
    ),
)
ARTIFACT_MANIFEST_LIFECYCLE = Lifecycle(
    object_name="ArtifactManifest",
    states=tuple(ArtifactManifestStatus),
    edges=ARTIFACT_MANIFEST_TRANSITIONS,
    initial_states=(ArtifactManifestStatus.PREPARED,),
    frozen_states=(
        ArtifactManifestStatus.STORED_VERIFIED,
        ArtifactManifestStatus.ABANDONED,
    ),
)
ARTIFACT_MANIFEST_ALLOWED_TRANSITIONS: dict[
    ArtifactManifestStatus, frozenset[ArtifactManifestStatus]
] = ARTIFACT_MANIFEST_LIFECYCLE.allowed_transitions()

GENERATION_TASK_ALLOWED_TRANSITIONS: dict[GenerationTaskStatus, frozenset[GenerationTaskStatus]] = (
    GENERATION_TASK_LIFECYCLE.allowed_transitions()
)
