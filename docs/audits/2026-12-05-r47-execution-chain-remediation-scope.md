# R47 执行链完整性：整改范围与验收矩阵

> **本文性质**：只读定位与整改范围界定，**不授权实施**。基于 `origin/main` @ `9f2af388`
> （PR #83 合并后）取证，取证时间 2026-12-05。
> 本轮未修改代码、迁移、契约；未提交、未推送、未触发 CI。文中所有行号对应该提交，
> 主线后续变动需重新核对。

## 1. 结论摘要

在最新 `main` 上复核，此前发现的 GenerationSpec 问题**全部仍然存在**，其中两项达到 P0，
且两者叠加后的实际后果比原判断更严重：

| 编号 | 问题 | 级别 | 实测后果 |
|---|---|---|---|
| P0-1 | 信封 `schema_version`(205) 与规格内容版本(1) 混用 | **P0** | 任何从数据库读出的规格都被 Worker 拒绝，生产生成路径**必然失败** |
| P0-2 | `__post_init__` 无条件重算并覆盖摘要 | **P0** | `spec-tampered` 判定退化为**自比较恒真**，篡改检测实际失效 |
| P1-3 | `generation_parameters` 未进入执行请求 | P1 | 冻结的参数从未到达网关，同规格两次执行可不一致 |
| P1-4 | `inline:` 无环境准入 | P1 | 生产 API 可创建无规格任务，绕过 LOCKED ShotSpec 派生 |
| P2-5 | 媒体类型白名单 > 适配器真实能力 | P2 | audio/video 创建时接受、执行时必然失败 |
| P2-6 | R47 迁移 downgrade 直接删规格表 | P2 | 正式规格数据随降级消失，不可对账 |
| P2-7 | 适配器引用被当作 `model_id` | P2 | 计价/审计/模型追溯口径错误 |

**一句话判断**：当前主线的 R47 只完成了「落库与约束」，**执行链与证据链尚未闭合**。
`docs/audits/2026-11-29-adr-r47-p2-implementation.md` §2 声称「执行器按规格取
prompt/媒体/尺寸/模型」，但参数一项并未贯通；同期没有任何测试覆盖 resolver，
因此这两个 P0 是「测试空白 + 单元级断言」共同放过的。

## 2. 证据索引

| 事实 | 位置 |
|---|---|
| 信封版本常量 `SCHEMA_VERSION = 205` | `packages/shared/entity.py:28` |
| 信封字段默认值 `schema_version: int = SCHEMA_VERSION` | `packages/shared/entity.py:65` |
| `class GenerationSpec(Entity)`，未覆盖该字段 | `services/production_planning/domain/generation_spec.py:202` |
| 规格内容版本常量 `SPEC_SCHEMA_VERSION = 1` | `services/production_planning/domain/generation_spec.py:51` |
| 写入时 `schema_version=spec.schema_version`（即 205） | `services/production_planning/repository/sqlalchemy_repos.py:205` |
| 读出时 `schema_version=model.schema_version`（即 205） | `services/production_planning/repository/sqlalchemy_repos.py:249` |
| resolver 比较 `spec.schema_version > SPEC_SCHEMA_VERSION` | `workers/generation/spec_resolver.py:77` |
| `__post_init__` 无条件重算并覆盖两个摘要 | `services/production_planning/domain/generation_spec.py:306-308` |
| 仓储把数据库摘要传入构造器（随即被覆盖） | `services/production_planning/repository/sqlalchemy_repos.py:273-274` |
| resolver 用重算值与 `spec.spec_sha256` 比较（自比较） | `workers/generation/spec_resolver.py:92-97` |
| `ResolvedGenerationInput` 无参数字段 | `workers/generation/spec_resolver.py:38-45` |
| 执行器构造 `GenerationRequest` 未传 `extra` | `workers/generation/executor.py:246-252` |
| 端口已有 `extra` 透传字段 | `adapters/model_gateway/ports.py:64` |
| 适配器会合并 `extra`（禁止覆盖 model/prompt/n/response_format） | `adapters/model_gateway/openai_compatible.py:113` |
| 内联路径仅校验前缀，无环境判断 | `services/production_planning/service/generation_service.py:151-168` |
| 库层 CHECK 允许 `inline:` 且 `generation_spec_id IS NULL` | `services/production_planning/repository/orm.py:102,133` |
| 媒体白名单含 video/audio | `services/production_planning/domain/generation_spec.py:59` |
| 路线类型映射 video/audio | `services/production_planning/service/generation_service.py:49-50` |
| 唯一真实适配器只走 `POST /images/generations`，无 video/audio 分支 | `adapters/model_gateway/openai_compatible.py:1` |
| downgrade 直接 `drop_table(generation_specs)` | `data/migrations/versions/a9b0c1d2e3f4_generation_spec_r47.py:205-228` |
| resolver 已接入生产 wiring | `workers/generation/__main__.py:175` |
| `model_id=model_adapter_ref` | `services/production_planning/domain/generation_spec.py:415,437` |
| `provider` 由适配器引用前缀派生 | `services/production_planning/service/generation_service.py:68` |

## 3. P0-1 版本语义：两个版本被当成一个

### 3.1 事实链

1. `GenerationSpec` 继承 `Entity`，信封字段 `schema_version` 默认取全局常量 **205**；
2. 该对象的仓储在写入与读出两侧都直接使用 `spec.schema_version`，因此数据库
   `generation_specs.schema_version` 存的是 **205**；
3. Worker 侧的 `SPEC_SCHEMA_VERSION = 1` 表达的是**规格内容结构版本**，却拿去与
   信封版本比较：`if spec.schema_version > SPEC_SCHEMA_VERSION`；
4. 于是 `205 > 1` 恒成立 → 抛出 `spec-schema-version-unsupported` →
   执行器把任务置为失败终态。

**结论**：这不是「偶发拒绝」，而是**生产生成路径 100% 不可执行**。任何经
`_derive_spec()` 落库、再由 `RepositorySpecResolver` 读取的规格都会命中该分支。

### 3.2 为什么没有被测试发现

- `tests/` 下检索 `RepositorySpecResolver` / `spec_resolver` **无任何命中**；
- 现有集成测试（`test_generation_spec_pg.py`、`test_generation_spec_isolation_pg.py`）
  验证的是表约束、复合 FK、RLS 与 ACL，不经过 resolver；
- 单元测试直接构造领域对象，不经过数据库往返，因此拿不到 205 这个值。

### 3.3 修复方向（需 Owner 裁决选型）

| 方案 | 做法 | 风险 |
|---|---|---|
| **A（建议）** | 新增独立的**内容结构版本**列（如 `spec_schema_version`），进身份域；信封 `schema_version` 继续表示实体信封版本；resolver 只比较内容版本 | 需同步契约、ORM、迁移、冻结重签；一次性成本最高 |
| B | `GenerationSpec` 覆盖 `schema_version = SPEC_SCHEMA_VERSION` | 破坏「所有实体共用信封版本」的一致性，`alembic check`/契约/升级路径都要为特例开口 |
| C | 把比较改成放行 205 | **禁止**：等于放弃内容版本判定，未来结构升级无法 fail-closed |

### 3.4 验收判据

- 从真实数据库读出、由 resolver 解析的规格**必须成功**（不再是 `spec-schema-version-unsupported`）；
- 内容版本被提升到未支持值时**必须 fail-closed**，错误码可区分于「信封版本不匹配」；
- 契约（`object_schemas.schema.json`）、`schema_field_signatures.yaml`、ORM、迁移、
  冻结清单同步更新，`contract_check` 与 `freeze_manifest --check` 通过；
- 新增集成测试：真实 PostgreSQL + 真实领域角色 + 仓储往返 + resolver，覆盖
  「同版本通过 / 高版本拒绝 / 低版本按契约处理」。

## 4. P0-2 双哈希：校验存在但恒为真

### 4.1 事实链

1. `GenerationSpec.__post_init__` 末尾**无条件**执行
   `self.prompt_sha256 = sha256(prompt_text)` 与
   `self.spec_sha256 = compute_spec_sha256(...)`；
2. 仓储 `_spec_to_domain()` 先把数据库里的 `spec_sha256` / `prompt_sha256` 传入构造器；
3. 构造过程中这两个值被**重算覆盖**，数据库原值就此丢失；
4. resolver 第 92–97 行「重算后与 `spec.spec_sha256` 比较」——右值已经是刚重算的结果，
   比较恒真。

**结论**：正文被篡改（而摘要列未同步修改）时不会产出 `spec-tampered`；
`spec-tampered` 这条失败码在正文篡改场景下是**死代码**。摘要列因此失去独立校验价值，
只剩「写入时自证」。

### 4.2 修复方向

- 区分两条构造路径：**新建**（需要计算摘要）与**从持久化重建**（必须保留登记摘要并比对）；
- 建议引入显式工厂（如 `GenerationSpec.rehydrate(...)`）承担重建语义，`__post_init__`
  只做格式规范化与不变量校验，不再覆盖已登记的摘要；
- 明确哪些字段参与 `identity_payload()`，哪些是派生列（`prompt_sha256` 不进身份域，
  但仍需与正文一致）。

### 4.3 验收判据

四类负向用例都必须返回 `spec-tampered`（而不是 500 或 `VALIDATION_ERROR`）：

1. 篡改正文、摘要不变；
2. 篡改摘要、正文不变；
3. 摘要列为空/NULL；
4. 摘要列非合法 hex 或长度错误。

并且：正常规格仍可解析；`identity_payload()` 变更必须导致 `spec_sha256` 变化。

## 5. P1-3 参数透传：冻结了但没有执行

### 5.1 事实链

`generation_parameters` 进入规格摘要（`generation_spec.py:221`），但：

- `ResolvedGenerationInput` 只有 `prompt / media_type / size / model_id / provider`
  五个字段，**没有参数**（`spec_resolver.py:38-45`）；
- 执行器构造 `GenerationRequest` 时只传 `task_id / prompt / model / media_type / size`
  （`executor.py:246-252`）；
- 端口层的 `extra` 字段（`ports.py:64`）与适配器合并逻辑
  （`openai_compatible.py:113`）都已就绪，但没有任何调用方填充它。

**结论**：`guidance_scale / seed / steps` 被冻结、被计入规格摘要，却从未进入请求。
「同一规格两次执行结果应一致」这一前提在参数维度上不成立。

### 5.2 修复方向

- `ResolvedGenerationInput` 增加 `parameters: Mapping[str, Any]`；
- 执行器 `extra=resolved.parameters`，不做二次解释或默认值填充；
- 参数白名单只保留一处（领域 + 契约），网关侧「禁止覆盖 model/prompt/n/response_format」
  的既有约束继续生效。

### 5.3 验收判据

- FakeGateway 捕获的 `request.extra` 与规格 `generation_parameters` **逐键相等**；
- 规格无参数时 `extra` 为空字典（不注入默认值）；
- 端到端（派生 → 落库 → resolver → 执行器 → 网关）一次请求的 payload 可被复核为
  与冻结规格一致；
- 参数被篡改时命中 P0-2 的 `spec-tampered`。

## 6. P1-4 inline 准入：只有注释，没有开关

### 6.1 事实链

`generation_service.py:151-168`：只要 `prompt_ref` 以 `inline:` 开头即放行，且
`shot_spec_id` 为空时直接建任务；全文件检索 `allow_inline` / `ALLOW_INLINE` /
`app_env` **无命中**。库层 CHECK（`orm.py:102,133`）表达的是「inline 与 spec 互斥」，
不表达「生产禁止」。

**结论**：「只有 E2E 允许」是注释里的约定，不是可执行的约束。生产 API 可创建
`prompt_ref=inline:...`、`generation_spec_id IS NULL` 的任务，整条
「LOCKED ShotSpec → 派生 → 冻结」的链条被旁路。

### 6.2 修复方向

- 增加显式配置开关（如 `GENERATION_INLINE_ENABLED`），默认 `false`，
  在 `app_env=production` 下**强制 false 且不可被请求体/请求头覆盖**；
- E2E 与本地联调走独立、受控入口（测试专用路由或 fixture 直建），不依赖生产 API 的开关；
- 库层 CHECK 保留（它管互斥，不管准入）；拒绝必须发生在写入前。

### 6.3 验收判据

- 生产配置下 `inline:` 请求返回明确业务错误码（非 500），且**不留任务行**；
- 开关打开的非生产环境可创建，且任务行 `generation_spec_id IS NULL`；
- 有测试证明开关无法通过请求体、请求头或查询参数覆盖；
- 生产任务（省略 `prompt_ref`）路径不受影响。

## 7. P2-5 媒体能力：准入承诺大于实际能力

`MEDIA_TYPES` 含 `video/mp4`、`video/webm`、`audio/wav`
（`generation_spec.py:59`），路线类型也映射到 video/audio
（`generation_service.py:49-50`），库层 CHECK 同样放行（`orm.py:183-184`）。
但唯一的真实适配器只调用 `POST {base}/images/generations`
（`openai_compatible.py:1`），全文件无 video/audio 端点分支。

**修复方向**：能力声明必须来自适配器注册表，而非领域常量；未实现类型在**创建期**
拒绝（明确错误码，说明能力未开放），白名单保留以便后续开放。

**验收**：创建 video/audio 规格或任务被拒绝，且拒绝发生在规格落库前；image 路径不受影响；
新增媒体类型时必须同时提供适配器能力与测试，否则闸门失败。

## 8. P2-6 downgrade：删表即删数据

`a9b0c1d2e3f4_generation_spec_r47.py:205-228` 的 `downgrade()` 直接
`drop_table(generation_specs)`，文档字符串写明「已冻结的规格行随表消失——本迁移不回填」。

**修复方向**：降级前置守卫——存在规格行时拒绝，并给出导出/归档的可执行指令；
或先迁入 `generation_specs_archive` 再删原表。强行降级需显式确认参数。

**验收**：空表可正常降级；有数据时拒绝且提示可执行；确认降级后数据可在归档表读回
（若采用归档方案）；不得以「CI 里没数据」证明安全。

## 9. P2-7 适配器引用冒充模型标识

`generation_spec.py:415,437` 直接把 `model_adapter_ref` 赋给 `model_id`；
`generation_service.py:68` 的 `_provider_for_model()` 按引用前缀解析 `provider`。

**后果**：`model_id` 同时承担「路由标识」与「计价/审计实体」两种语义。换适配器等于换模型，
预算按模型计价的口径随之漂移；审计时无法回答「这次生成实际用的哪个模型」。

**修复方向**：拆成两个字段——`adapter_ref`（路由）与 `model_id`（计价/审计实体）；
由生产路线或显式映射提供真实 `model_id`；映射缺失时 fail-closed，不回落到引用字符串。

**验收**：规格同时记录两者；网关 payload 的 `model` 来自 `model_id`；预算计价绑定
`model_id`；未映射配置在创建期报错。

## 10. 修复验收矩阵

| 编号 | 修复证据 | 必须通过的测试（真实 PostgreSQL 优先） | 证据形式 |
|---|---|---|---|
| P0-1 | 内容版本独立列 + resolver 改判 | 库往返后解析成功；高版本 fail-closed；契约/冻结同步 | 集成测试 + `contract_check` + `freeze_manifest --check` |
| P0-2 | 重建路径保留登记摘要 | 四类篡改均返回 `spec-tampered`；正常路径通过 | 单元 + 集成（真实库改行后读回） |
| P1-3 | 参数字段贯通至 `extra` | FakeGateway 捕获值逐键相等；空参数不注入默认 | 单元 + 端到端 payload 复核 |
| P1-4 | 环境开关强制关闭 | 生产拒绝且无残留行；开关不可被请求覆盖 | API 集成测试 |
| P2-5 | 能力来自适配器注册表 | video/audio 创建期拒绝；image 不受影响 | API + 单元 |
| P2-6 | downgrade 守卫/归档 | 有数据拒绝降级；空表可通过 | 迁移集成测试（有数据/无数据两态） |
| P2-7 | adapter_ref 与 model_id 拆分 | 两者分别落库；payload.model 来自 model_id；未映射报错 | 单元 + 端到端 |

**共同前置**：上述测试必须使用真实项目角色（`production_planning_role`）与真实 RLS，
不得用超级用户连接冒充通过。

## 11. 执行顺序

| 阶段 | 内容 | 完成判据 |
|---|---|---|
| 1 | R47 执行链整改：P0-1、P0-2、P1-3、P1-4 | 第 10 节前四行全绿；新增 resolver 集成测试 |
| 2 | 真实 PostgreSQL 验证：双会话并发、租户隔离、篡改拒绝、任务幂等、有数据降级保护 | 全部由真实角色执行并留档 |
| 3 | 目标环境 E3 → E2 → E1 → E4 | 按 `docs/runbooks/target-environment-acceptance.md:48-51` 的顺序取得原始证据 |
| 4 | 真实模型网关 P3：`base_url`、凭据、可用 `model_id`、产物取回、商用授权 | 先验证网关，再开放真实生成 |
| 5 | Phase 1 生产准入复审 | A1/A2、B1–B5 逐项按证据复核，Owner 签署 |

阶段 3 可与阶段 1/2 并行（资源窗口独立），但 **E1 必须在 E2 的可重试语义稳定之后**，
E4 又必须在数据量与实例数固定之后——顺序不可重排。

## 12. 本轮明确不做（ADR-R48 已有裁决）

| 事项 | 处理 |
|---|---|
| `GateInstance` 新表 | 不建，使用不可变决策的只读投影 |
| `ModelInvocation` 调用账本 | 暂不建，等真实 Provider 路径 |
| QC 语义检测 | 不启用，等基准集与真值协议 |
| 8 个未实现能力的负向测试缺口 | 显式保留，不用虚假测试填数 |
| Worker 跨服务 Repository 直连 | 只减不增，触碰时逐步收敛 |
| R42 迁移 Temporal | 不做，遵守 ADR-R44 |

**不得宣传为完整闭环的两处**：Gate 准入投影已实现但**真实交付入口未实现**；
预算受理硬门禁已实现但 **Worker 自动 RELEASE / SETTLE 未闭环**。

## 13. 需 Owner 裁决的三个设计选择

1. **版本语义**：选方案 A（内容版本独立列）还是 B（覆盖信封版本）。建议 A——
   B 会让「所有实体共用信封版本」出现特例，`alembic check`、契约、冻结清单都要为它开口。
2. **摘要重建**：引入 `rehydrate()` 工厂，还是在构造器上加「是否来自持久化」参数。
   建议前者——后者会让每个调用点都可能传错。
3. **`model_id` 来源**：由生产路线字段提供，还是新增适配器→模型的映射表。
   建议路线字段优先、映射表兜底，并在映射缺失时 fail-closed。

这三项确认后，阶段 1 才可进入实施授权。**在此之前本文不代表实施授权。**

## 14. 边界声明

- 本轮只读：未修改代码、迁移、契约、授权矩阵；未创建分支、未提交、未推送、未触发 CI。
- 新增内容仅本文件；工作区在取证前后均为干净状态（`main` @ `9f2af388`）。
- 结论基于该提交的行号；主线推进后需重新核对，不复用本文行号做实施依据。
