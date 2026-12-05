# P1-WP-03 运行时证据映射：约束绑定是否真正有效（只读审计）

- **审计基准**：`main @ 7d074c3`（工作区干净，与 `origin/main` 同步）
- **审计性质**：只读。未改代码、未改契约、未补测试、未动迁移、未创建 PR、未提交。
- **审计时点**：2026-12-05
- **编号口径**：按 `2026-12-05-audit-baseline-and-wp-namespace.md`，本轮使用 `P1-WP-03`。历史 `WP-0x` 引用必须带 `G1-` / `G2-` / `G3-` 前缀。

## 0. 本轮要回答的唯一命题

> 生成任务是否只能消费与当前 `ShotRevision` 对应、已经锁定且可验证的 `ShotVisualPlan` / `ConstraintPack`？

判定规则（本轮自定，写在最前面以免事后调整口径）：

- 「数据库里有外键」不算证明；
- 「任务行里有 `constraint_snapshot_id`」不算证明；
- 只有**写入路径读取了对象、校验了状态与版本、且校验失败会阻止写入**，才算闭环；
- 执行侧还必须能证明「依据在执行时仍然成立」。

按此口径，结论是 **不成立**：生成链对 `ShotVisualPlan` 与 `ConstraintPack` 均为零消费，实际唯一的门是 `ShotSpec.LOCKED`。

---

## 1. 三处口径校准（Owner 指定）

### 1.1 ShotRevision 字段分层

此前报告出现过「21 项」与「19 项」两个数字。实测分层如下（`contracts/schemas/object_schemas.schema.json#ShotRevision`）：

| 口径 | 数量 | 说明 |
|---|---|---|
| `properties` 总数 | **38** | 契约定义的全部字段 |
| `required` 总数 | **31** | 其中含信封字段 |
| 其中信封/系统字段 | **10** | `entity_id`、`entity_type`、`schema_version`、`entity_version`、`status`、`owner_module`、`created_at`、`created_by`、`updated_at`、`audit_ref` |
| **必填业务字段** | **21** | 31 − 10 |
| 非必填业务字段 | **7** | `constraint_pack_id`、`source_draft_ref`、`source_candidate_refs`、`supersedes_shot_revision_id`、`change_summary`、`changed_fields`、`provenance` |

**「21」对应「必填业务字段」，不是 `required` 总数（31），也不是 `properties` 总数（38）。**

**同时更正上一轮一处错误表述。** 我曾写「21 项必填业务字段（含 `script_anchors`、`basis_script_revision_id`、`supersedes`、`provenance`）」。实测：

| 字段 | 是否 required |
|---|---|
| `script_anchors` | 是（`minItems: 1`） |
| `basis_script_revision_id` | 是 |
| `supersedes_shot_revision_id` | **否**（`string\|null`，首版为空） |
| `provenance` | **否**（人工创建时整体为空） |

即上轮把 2 个可选字段误列为必填。这不改变「上游 `ScriptRevision` 缺正文载体」的结论，但原句作为证据是不准确的。

### 1.2 交付授权必须分成两层

两层不可混说，因为**只有第二层会硬阻断**：

| 层 | 事实 | 影响面（实测） | 是否阻断 |
|---|---|---|---|
| **A：机器可执行角色键缺失** | `action_registry.yaml` 未配 `allowed_roles`，`principal_seats()` 回退到解析 `allowed_principals` 散文 | 108 个动作中 **107 个**未配 | **不阻断**。回退解析总能产出至少 1 个席位；实测「席位解析为空」的动作数为 **0** |
| **B：多席位会签** | 散文里用 `+` 表达会签，解析出 ≥2 席位 | 108 个动作中 **2 个**：`DELIVERY.MANIFEST.APPROVE`（2 席位）、`COMMUNITY.REUSE.APPROVE`（3 席位） | **硬阻断**。`rbac.py:90-106` 对多席位无条件抛「当前授权链不支持多主体累积审批」 |

因此上一轮把「四个交付动作 `allowed_role_keys` 全空」与「APPROVE 会签被判拒」并列为同一组证据，是**混淆了两层**。精确表述应为：

- 层 A 是**平台级**现象（107/108），不是交付动作专有；它使授权面依赖中文散文解析，属治理脆弱性，不是死接口。
- 层 B 是**动作级**硬缺陷，全平台仅 2 例，`DELIVERY.MANIFEST.CREATE` / `READ` / `RELEASE` 均为单席位，**授权层不阻断**。

修正后的结论：`DELIVERY.MANIFEST.APPROVE` 写出来必然 403；另外三个动作写出来是能通过的，缺的是语义与状态机（见上一轮 D-1～D-8），不能拿「授权全坏」概括。

### 1.3 P1-WP-03 不预设绑定方式

本轮不讨论「应该用外键、快照表还是事实投影」。只回答「现有实现是否让约束真正生效」。实现方案属 D/S 清单之后的新裁决，不在本轮。

---

## 2. 闭环矩阵（八个判定问题）

图例：`已证明` / `部分证明` / `未证明` / `明确缺陷`。

| # | 判定问题 | 结论 | 证据 |
|---|---|---|---|
| Q1 | `ShotVisualPlan` 的权威对象、版本与锁定语义 | **未证明（且不可执行）** | 契约有 20 字段全必填、状态机声明 6 态；但 `services/`、`apps/`、`workers/` 中 `ShotVisualPlan` **0 处**，`action_registry.yaml` 中 **0 个动作**。无入口即无法创建，版本与锁定语义只存在于文档 |
| Q2 | `ConstraintPack` 的适用范围、版本与锁定语义 | **已证明（对象自身闭合）** | `constraint_pack.py:62-64` 适用性枚举；`:271-278` CP-4（NOT_APPLICABLE 不得带内容）；`:316-338` LOCK 要求 `approved_by`/`approved_at`/内容非空；库层 `uq_constraint_pack_version`、`uq_constraint_pack_single_active`、`ck_constraint_packs_*`、`trg_constraint_packs_shots`。CP-1…CP-6 已定级 `RUNTIME_ENFORCED` |
| Q3 | 两者与 `ShotRevision` 的关联关系 | **明确缺陷** | 只有 `ShotRevision.constraint_pack_id` 一个字符串：无外键、无 CHECK、无词表校验（详见 §3）。`ShotVisualPlan` 只 `shot_id`，不指向修订 |
| Q4 | `GenerationSpec` 派生时是否读取正确版本 | **明确缺陷** | 生成域对 `ConstraintPack` **零引用**：`services/production_planning/` 与 `workers/generation/` 对 `ConstraintPack` / `constraint_pack` 均 0 命中。派生函数自述「约束快照（**无对象，显式跳过**）」（`generation_spec.py:484-485`） |
| Q5 | 任务创建后是否冻结约束快照 | **部分证明（只冻结了一个字符串）** | `constraint_snapshot_id` 参与 `spec_sha256` 计算（`generation_spec.py:188`、`:510`）；**在摘要校验路径被调用且校验逻辑正确的前提下**，对该字段的未同步修改可被发现。这不等于数据库不可变约束：有权限同时改写字段与 `spec_sha256` 的主体仍可绕过（§4 另证任务行同名字段本就可漂移）。除此之外**内容从未被捕获**。对照：同一份规格冻结了 `size_policy_id`+`version`、`template_version`、`derivation_version` 三个带版本的引用，约束只有一个无版本号的字符串 |
| Q6 | Worker 是否重新校验关联、锁定状态和摘要 | **部分证明** | `spec_resolver.py` 复核 6 项：`prompt_ref` 等式、存在性、租户、`spec_schema_version`、项目/修订一致、双哈希、`ShotSpec` 仍 `LOCKED`。**不校验** `constraint_snapshot_id`，`ResolvedGenerationInput`（`:42-56`）根本不携带它 |
| Q7 | 修改或撤销约束后，既有任务的语义 | **未证明（无传播，也无声明）** | `workers/` 中 `REVOKED` / `STALE` **0 命中**；`GenerationSpec` 无生命周期（`NO_LIFECYCLE`，写入即冻结）。既没有失效传播，也没有任何文档声明「已冻结任务不受撤销影响」——沉默不是裁决 |
| Q8 | 并发修改、重复创建和重试是否可能绕过约束 | **部分证明** | 幂等键 `(tenant_id, generation_task_id)`：同键不同 `constraint_snapshot_id` 返回 409（`generation_service.py:354`）；并发插入由 `(tenant_id, generation_spec_id)` 唯一约束 + SAVEPOINT 裁决（`sqlalchemy_repos.py:369-401`）。但「绕过」在此处无意义——没有任何约束被强制执行；另见 §4 的任务行漂移 |

---

## 3. 缺陷 1：三条互不关联的自由字符串

系统里存在三个「约束引用」，彼此不引用同一对象，也不互相校验：

| 位置 | 类型 | 来源 | 校验 |
|---|---|---|---|
| `ShotRevision.constraint_pack_id` | `String(64)` NULL | AI 草案 `spec.get("constraint_pack_id")`（`shot_draft_service.py:498`） | 无外键、无 CHECK、无词表 |
| `GenerationSpec` / `GenerationTask.constraint_snapshot_id` | `String(128)` NOT NULL | 请求体 `Field(..., min_length=1, max_length=128)`（`generation_routes.py:114`） | 仅非空 |
| `GateDecision.constraint_snapshot_id` | `String(128)` 默认 `""` | 请求体（`gate_routes.py:53`） | 可选，默认空 |

`"x"` 在三处都是合法值。三个字段名字不同（`constraint_pack_id` vs `constraint_snapshot_id`），语义是否同一件事，契约未声明。

### 3.1 适用性字段：契约有语义，三层都不执行

契约对 `ShotRevision` 的要求是明确的：

- `constraint_pack_applicability`：**required**，`enum: ["BOUND", "NOT_APPLICABLE"]`，描述「留空既可能是没有约束也可能是忘了绑」；
- `constraint_pack_id`：`string|null`，描述「`applicability=BOUND` 时必填」。

三层实测：

| 层 | 事实 |
|---|---|
| 库 | `a13b0c1d2e3f:342` `constraint_pack_applicability` NOT NULL、`:343` `constraint_pack_id` NULL；该表**唯一** CHECK 是 `ck_shot_revisions_identity_single`（`:365-367`）。无适用性 CHECK、无外键 |
| 领域 | `shot_revision.py:71-94` 只校验非空与长度 |
| 服务 | 值直接取自 AI 草案文本（`shot_draft_service.py:497-498`） |

**实测（本机执行，非阅读推断）**：

```
BOUND + constraint_pack_id=None  -> 构造成功
constraint_pack_applicability='GARBAGE' -> 构造成功
```

也就是说，「声明已绑定约束却不给包」「填一个契约里不存在的取值」两种输入当前都能写进库。

**一条容易误判的线索**：`data/migrations/pending/feat-ownership/n4b5c6d7e8f9:105,135-136` 里确实有这两条 CHECK（`applicability IN ('BOUND','NOT_APPLICABLE')` 与 `BOUND ↔ constraint_pack_id NOT NULL`）。但该目录的 README 首行即写「**2026-11-26 处置结论：不合并，保留为历史设计存档**」「本目录仍在 alembic 扫描范围之外，不参与 `alembic upgrade head`」。**这两条约束从未进入 main 链**，不能作为「不变量已由库层保证」的证据。

### 3.2 两套适用性词表

- `ConstraintPack.applicability`：`APPLICABLE` / `NOT_APPLICABLE`（`constraint_pack.py:62-64`；API 同值，`shot_planning_routes.py:677`）
- `ShotRevision.constraint_pack_applicability`：`BOUND` / `NOT_APPLICABLE`（契约枚举）

同一个语义，两个词。契约本身不约束：`ConstraintPack.applicability` 在 schema 里只是 `{"type": "string"}`，没有枚举。因此「谁说了算」目前没有单一事实源，任一侧改动都不会被对方发现。

---

## 4. 缺陷 2：任务行的约束引用可以漂移

`generation_tasks.constraint_snapshot_id` 为 `String(128)` NOT NULL（`a0b1c2d3e4f5:146`），授权为 `SELECT INSERT UPDATE`（`db_grants.py:430-434`，注释明确 UPDATE 用于状态推进），**没有列级限制，也没有不可变触发器**（`grep generation_tasks | trigger/immutable` 为空）。

而 `spec_resolver.py:103-110` 只比 `project_id` 与 `shot_revision_id`，**不比 `constraint_snapshot_id`**。

后果：规格里的快照 id 在身份域内（可通过摘要校验发现未同步修改），任务行里的同一字段不在身份域内。改任务行那一列不会被任何一处发现，而「谁在什么约束下生成了什么」恰恰读的是任务行。这是哈希覆盖范围与证据读点不一致，不是理论风险。

---

## 5. 当前授权矩阵下的结构性阻断

### 5.1 本节证明范围（先限定，避免过度外推）

本节证明的是：**`db_grants.py` 所定义的授权矩阵中，没有授予生成域对 `constraint_packs` 的跨域读取**。

它**不**证明「所有可能的跨域访问路径都不存在」。至少三类路径不在本节证据范围内：

1. 新增代码使用独立连接/独立数据库角色绕过域角色；
2. 在生成域新增事实投影表（由项目域写入、生成域只读）；
3. 经内部 HTTP/服务调用他域只读接口。

对第 3 类，本轮另做了一次检索：`workers/generation/` 与 `services/production_planning/` 中 `httpx` / `requests` / `aiohttp` / `http://` 均 **0 命中**，即当前没有任何既有的内部调用实现。但这只说明「当前没有」，不是「结构上不可能」。

因此本文其余各处的「结构性」，一律限定为**当前授权矩阵下的结构性**。

### 5.2 授权事实

`packages/shared/db_grants.py` 里 `source='cross_domain'` 的授权共 **3 条**：

```
('projects',  'SELECT')
('shot_specs', 'SELECT')   # 10 列列级只读，注释写明供 GENERATION.REQUEST 派生规格
('projects',  'SELECT')
```

`constraint_packs` 只有 `PROJECT_PLANNING` 自域授权，**在当前矩阵中没有任何跨域只读**。

这意味着「让派生读取约束包」在当前授权矩阵下**不是加几行代码就能做的**：它需要新增一条跨域列级授权，属治理动作。它也解释了 §2-Q4 的零引用不是疏漏——在当前矩阵下读不到。

同一矩阵里 `ShotSpec` 有跨域列级授权、`constraint_packs` 没有，说明跨域读取在本项目是**逐项显式授予**的，不存在「同域即默认可读」的兜底。

---

## 6. 「当前 ShotRevision」这一半目前不可达

命题里「与**当前** `ShotRevision` 对应」隐含修订会换代。实测：

- `SHOT.REVISION.CONFIRM` 创建时硬编码 `revision_no=1`（`shot_draft_service.py:491`），且每次都新建 `Shot`；
- 仓储有 `next_revision_no()`（`shot_planning_sqlalchemy_repos.py:446`），但**生产代码零调用**（仅测试替身实现）；
- `ShotSpec` 状态机只有 `DRAFT → LOCKED`，`LOCKED` 为冻结态，**没有失效态**（`state_machines.yaml:884-893`）。

因此：

- `ShotRevision` 的 `ACTIVE → SUPERSEDED` 边在运行时不可达；
- 「旧修订仍可派生生成」这一风险**当前不可复现**，因为不存在第二修订；
- 但这也意味着「与当前修订对应」这条要求**无法被验证**——不是通过了，是没有场景。

一旦修订换代能力落地（`next_revision_no` 接线），由于 `ShotSpec` 无失效态且 Worker 只查 `ShotSpec.LOCKED`，旧修订会立刻变成可派生路径。这是**待发生的缺陷**，不是当前缺陷。

---

## 7. 附带发现：锁定维度取了但没人用

`ShotSpecFacts.locked_dimensions` 存在（`generation_spec.py:242`），列级授权专门给了它（`db_grants.py` 的 10 列清单），查询也确实取了（`sqlalchemy_repos.py:41,472`）——但派生与渲染都不使用它：

- `derive_spec()` 不读 `locked_dimensions`；
- `render_prompt()` 只渲染 4 个字段：`camera_path`、`subject_paths`、`shot_size_changes`、`aspect_ratio`（`generation_template.py:24-29`）。

于是「锁定维度」既不进提示词，也不进生成参数，也不进约束校验。它是被授权读取、被装载、然后被丢弃的事实。这与 §2-Q5 同源：规格冻结了引用，但没有把引用对应的**内容**变成输入。

---

## 8. 与已登记债务的对账

本轮结论不是新发现，而是对既有登记的一次运行时核对。区别在于：登记说「未落地」，本轮给出「为什么未落地、落地要动哪几层」。

| 登记位置 | 原文 | 本轮核对 |
|---|---|---|
| `contracts/phase0/contract_amendments.yaml:1132`、`:1177` | 「CP-7（只有 ACTIVE 可作生成输入）保持 `RUNTIME_PENDING`：生成域尚未落地，无消费者可校验」 | **仍成立**。生成域零消费（§2-Q4），且结构上无权读取（§5） |
| `docs/audits/2026-11-21-...baseline.md` R-003 | `[R-OPEN]`，验收标准「单用例走通并验证 CP-7」 | **仍为 OPEN**。无 pack→generation 的集成或 E2E 用例：`tests/integration` 中 `test_constraint_pack_boundaries.py` 8 个用例全部是包内不变量（跨租户不可见、同租户、镜头存在、单 ACTIVE、版本唯一、库层强制、NOT_APPLICABLE 空），**无一断言「约束阻止生成」** |
| `contracts/runtime/state_machine_gaps.yaml:47-51` | 「已清空：ConstraintPack 三条治理边由 `CONSTRAINT.PACK.STATUS.CHANGE` 提供运行时入口（R16）」 | **成立**。路由确在 `shot_planning_routes.py:807`，服务 `change_status` 支持 REVOKED/STALE/SUPERSEDED。上一轮我引用的「STATUS.CHANGE 尚未实现」出自 `contract_amendments.yaml` 的 `residual_risks`（2026-11-21 快照）与 `db_grants.py` 注释，**该两处已过期**，应以上面的 gaps 台账为准 |
| 同文件 `residual_risks` | 「三条治理边无运行时入口……只能靠人工改库」 | **已过期**。这是本轮纠正的三处引用之一 |

这条对账本身有治理价值：**两份台账对同一件事给出相反结论**，而 `contract_amendments.yaml` 是追加式历史记录、`state_machine_gaps.yaml` 是当前债务台账。后续引用必须指明是哪一份，否则会重演「按过期快照判定现状」。

---

## 9. 结论

### 9.1 已证明

1. `ConstraintPack` 对象自身闭合：CP-1…CP-6 双层强制（领域 + 库），LOCK 需审批人/时间/内容，单包单 ACTIVE，`shot_ids` 由触发器保证真实且同项目。
2. `GenerationSpec` 身份完整：`constraint_snapshot_id` 参与 `spec_sha256`；在校验被调用且校验逻辑正确的前提下，未同步修改可被发现（不排除同时改写字段与摘要的有权主体）。幂等键与并发插入有唯一约束兜底。
3. Worker 执行前会复核 `ShotSpec` 仍 `LOCKED` 且仍是规格绑定的那一份。
4. 生成域对 `ConstraintPack` 零引用；在当前授权矩阵下没有跨域读取路径（§5），因此不是遗忘，也不是「少写一行代码」。

### 9.2 部分证明

1. 「冻结约束快照」只冻结了标识符，未冻结内容；同规格对 `size_policy`/`template`/`derivation` 均按「id + version」冻结，唯约束无版本。
2. 并发与重试在幂等层面有防护，但保护的是「同一输入不产生两份规格」，不是「约束被遵守」。
3. Worker 复核了五项，未覆盖约束引用与修订状态。

### 9.3 未证明

1. `ShotVisualPlan` 的版本与锁定语义：无对象、无动作、无代码，不可执行。
2. 约束撤销/失效对既有任务的影响语义：无传播、无声明。
3. 「与当前 `ShotRevision` 对应」：修订换代不可达，要求无法被验证。

### 9.4 明确缺陷

1. `ShotRevision.constraint_pack_applicability` 的枚举与 `BOUND → constraint_pack_id` 条件，契约要求、三层不执行（实测两例均放行）。
2. `constraint_pack_id` 无外键、无 CHECK，可指向不存在的包。
3. 三处约束引用为互不关联的自由字符串，无单一事实源。
4. 适用性词表分裂为 `APPLICABLE` / `BOUND` 两套，契约未裁决。
5. `generation_tasks.constraint_snapshot_id` 可 UPDATE 且 Worker 不比对，任务行与冻结规格可漂移。
6. 当前授权矩阵未授予生成域对 `constraint_packs` 的跨域读权限，绑定无法在不改授权矩阵的前提下实现。

---

## 10. 待裁决（本轮不实现，不建议直接进开发）

| 编号 | 待裁决事项 | 为什么必须先裁决 |
|---|---|---|
| B-1 | 约束绑定的载体：`constraint_snapshot_id` 是「包的 entity_id」还是「包 + 版本」还是独立快照对象 | 决定是否需要版本字段、是否新增对象、是否需要新迁移。当前三种可能都无契约依据 |
| B-2 | 适用性词表归口：统一为 `BOUND` 还是 `APPLICABLE`，谁是权威 | 两侧已分叉，任选其一都要改另一侧；不裁决则任何校验都会误拒合法输入 |
| B-3 | `constraint_pack_id` 是否加外键，以及指向版本行还是逻辑包 | 包是「逻辑标识 + 版本行」双层结构（`constraint_pack.py:216-226`）。指向版本行可行但需新增列；指向逻辑包**当前不可行**——`constraint_pack_id` 单独不唯一（仅 `(constraint_pack_id, version)` 唯一 + 部分唯一索引），不能作为外键目标 |
| B-4 | 撤销/失效对既有 `REQUESTED`/`RUNNING` 任务的语义：阻断、放行、还是标记待复核 | 三种都要改 Worker 或引入传播；无裁决就实现等于把产品判断写进代码 |
| B-5 | 生成域读约束包的方式：跨域列级授权 + 只读端口（照 `shot_specs` 模式），还是由项目域投影事实 | 关系到是否新增治理授权，属矩阵变更 |
| B-6 | `ShotVisualPlan` 是否进入 Phase 1 主链 | 当前 0 动作 0 代码。若进，需先定动作集；若不进，需从 `phase_map.yaml:14` 的主链表述中移除，否则主链图与实际能力不一致 |
| B-7 | `ShotSpec.locked_dimensions` 的用途：进提示词、进生成参数，还是不参与生成 | 现在取而不用，属半成品；三种去向对 `template_version` 都有影响（进提示词即改模板，必须升版本） |

**建议顺序**：B-2 与 B-1 先行（它们决定后续所有校验的形态），B-5 与 B-3 次之（结构性变更），B-4 与 B-6 属产品判断，B-7 可独立。

> 这七项的**选项、代价与消解关系**已整理为独立决策材料：`docs/audits/2026-12-05-b1-b7-owner-decision-packet.md`。
> 本表的「待裁决」在材料中细化为可勾选的决策单，含「不做 / 缩减范围」选项及其程序代价；该材料同样不含实现方案。

---

## 11. 复跑清单

```bash
# 基准
git rev-parse HEAD            # 期望 7d074c32468a19241dd8d61c763f0876a53d5133

# Q1：ShotVisualPlan 无运行时
grep -rn "ShotVisualPlan" --include=*.py services/ apps/ workers/        # 期望空
grep -n "ShotVisualPlan" contracts/action_registry/action_registry.yaml  # 期望空

# Q4：生成域零消费
grep -rn "ConstraintPack\|constraint_pack" --include=*.py \
  services/production_planning/ workers/generation/                      # 期望空

# §5：跨域授权只有 3 条，均非 constraint_packs
grep -n "source=\"cross_domain\"" -B6 packages/shared/db_grants.py

# §3.1：领域层不拦（实测放行）
.venv/Scripts/python.exe -c "
from datetime import datetime, timezone; from uuid import uuid4
from services.project_planning.domain.shot_revision import ShotRevision
print(ShotRevision(entity_id=uuid4().hex, tenant_id=uuid4(), created_by='p',
  shot_id='s', project_id='p', episode_id='e', scene_id='c', revision_no=1,
  description='d', narrative_intent='n', character_refs=[], location_ref='l',
  prop_refs=[], creative_autonomy='a', risk={}, quality_profile='q',
  intent_ref={'intent_id':'i','intent_version':1}, basis_script_revision_id='r',
  script_anchors=['a'], change_origin='HUMAN', confirmed_by='u',
  confirmed_at=datetime.now(timezone.utc),
  constraint_pack_applicability='BOUND', constraint_pack_id=None).constraint_pack_id
"
# 期望输出 None（即「声明绑定但不给包」被接受）

# §1.2：授权两层
.venv/Scripts/python.exe -c "
from services.identity_access.action_registry import principal_seats, _load_registry
multi=[k for k in _load_registry() if len(principal_seats(k))>1]
print(len(_load_registry()), multi)"
# 期望 108 ['COMMUNITY.REUSE.APPROVE', 'DELIVERY.MANIFEST.APPROVE']

# §6：修订换代不可达
grep -rn "next_revision_no" --include=*.py services/ workers/ apps/ | grep -v "def "
# 期望空
```

---

## 12. 边界声明

- 本轮**不证明** V2.0.5 Phase 1 生产闭环；不证明真实 `USER_OWN_KEY` 调用、真实视频路线、ADR-R48 的 E3/E2/E1/E4。
- 本轮**未取证** `P1-WP-04`（真实生成与资产入库）、`P1-WP-05`（核心 QC 与人工 Gate）、`P1-WP-07`（完整 E2E）、`P1-WP-08`（目标环境验收）。文中任何关于 QC/Gate/Delivery 的表述仅限「约束引用在其入参上存在」，不外推其语义正确。
- 本轮**未改动**：任何代码、契约、schema、迁移、测试、基线、CI 配置。

---

## 13. 修订记录

| 版本 | 日期 | 变更 | 触发 |
|---|---|---|---|
| v1.0 | 2026-12-05 | 初稿 | 本轮只读审计 |
| v1.1 | 2026-12-05 | 三处证据措辞校准：① §2-Q5 与 §9.1-2 删除无条件的「不可篡改」，改为「参与 `spec_sha256`；在校验被调用且校验逻辑正确时可发现未同步修改，不排除同时改写字段与摘要的有权主体」；② §5 改名为「当前授权矩阵下的结构性阻断」，新增 §5.1 证明范围，明确不外推到独立角色、事实投影表、内部 HTTP 三类路径，并记录 `httpx`/`requests`/`aiohttp` 0 命中的实测；③ §10 的 B-3 由「外键指错层会让版本推进变成外键冲突」更正为「指向逻辑包当前不可行（外键目标列须唯一）」 | Owner 评审意见：哈希保护不等于数据库不可变；`db_grants.py` 证据不能扩大为「所有跨域路径都不存在」。第 ③ 项为编写决策材料时核对 `uq_constraint_pack_version` / `uq_constraint_pack_single_active` 后的自我更正 |

以上三处均为**表述收敛**，不改变 §9 的任何判定结论。
