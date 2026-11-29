# 空壳目录现状登记（2026-11-29）

本文件回答一个此前只能靠猜的问题：**仓库里那些只有 `.gitkeep` / `README` 的目录，到底是「已归属能力」还是「ROADMAP 占位」？**

判据：目录内没有任何可运行 `.py`（或只有 mock/空壳）即视为占位。占位目录必须满足三条：

1. 目录内 `README.md` 明确写 `ROADMAP · 未实现`；
2. 不被 `mypy` / `architecture_check` 当作已实现层（空目录无 `.py` 时自然跳过）；
3. 不进入契约的「已实现 action / 已实现状态机」清单。

## 现状

| 目录 | 当前状态 | 与 R16 裁决的关系 |
| --- | --- | --- |
| `services/blocking_service` | ROADMAP，空 | R16 裁定合并入 production_planning；尚未执行 |
| `services/creative_exploration` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `services/memory_learning` | ROADMAP，空 | R16 裁定填充（R16-D3-06）；未排期 |
| `services/model_gateway` | ROADMAP，空 | R16 裁定填充（PR-19）；未排期 |
| `services/observability` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `services/orchestrator` | ROADMAP，空 | R16 裁定合并入 production_planning；尚未执行 |
| `services/production_policy` | ROADMAP，空 | R16 裁定合并入 production_planning；尚未执行 |
| `services/rights_governance` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `agents/evaluators` / `planners` / `runtime` | ROADMAP，空 | R16 裁定删除；但 `technology-decision-matrix.md` TC-6 仍把 agents 作为 Phase 2 预留，冲突未裁决，故保留并标注 |
| `adapters/audio_models` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `adapters/blocking` | ROADMAP，空（Blender/Three.js/UE 三个子目录均只有 `.gitkeep`） | R16 裁定删除；尚未执行 |
| `adapters/external_tool` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `adapters/image_models` | ROADMAP，空 | R16 裁定填充（mock + http provider）；未排期 |
| `adapters/video_models` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `workers/delivery` | ROADMAP，空 | R16 裁定删除；尚未执行 |
| `workers/notifications` | ROADMAP，空 | R16 裁定删除；尚未执行 |

## Owner 裁决（2026-11-29，ADR-R48 §6）

**全部保留**。不删除、不合并、不改名。理由：

1. 这些目录是数据所有权与契约占位；删除会让后续立项重新发明边界，且是不可逆的结构变更；
2. 当前已统一标 `ROADMAP · 未实现`，不伪装成可用能力；
3. Phase 2 立项时逐目录复核；届时确认不再需要的，走「删除 + 契约修订 + 本表更新」，而不是在整改轮里顺手删。

本裁决替代此前「R16 删除 / 保留」的悬置状态；表中「R16 裁定删除；尚未执行」一律以本节为准：
**未执行且不再执行**，除非 Phase 2 复核另行裁决。

## 为什么不直接删除

R16 的删除裁决与 `docs/architecture/skeleton-implementation-checklist.md` 的「保留目录 + 补职责」、`technology-decision-matrix.md` TC-6 的「agents Phase 2 预留」互相冲突。2026-11-29 Owner 已在 ADR-R48 §6 明确选择**保留**，冲突以此为准；保留仍是可逆且可审计的：

- 目录保留，能力不被宣称；
- 每个占位目录有 `README.md` 状态；
- 本表作为唯一现状清单，`repository-structure.md` 不再把占位目录写成「已归属」。

## 退出条件

任一目录从本表移除，必须同时满足：

1. 目录内出现真实实现与测试；
2. 对应的 action/状态机从 `not_implemented` 债务转为已实现；
3. 本表与 `repository-structure.md` 同步更新。

未满足以上三条而把目录写成「已实现」，就是文档成熟度高于代码事实的旧病复发。
