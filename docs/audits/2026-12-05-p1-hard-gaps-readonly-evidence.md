# P1 硬缺口只读证据映射：DeliveryManifest 与 ScriptRevision

**审计基准**：`main` @ `2d7cc6c`
**编号约定**：本文使用 `P1-WP-06`（交付清单）、`P1-WP-02`（剧本导入），映射见
`2026-12-05-audit-baseline-and-wp-namespace.md`
**方式**：只读。未修改代码、契约、迁移或数据库；未创建分支。

本文只回答"现状是什么、缺口在哪、哪些必须由 Owner 裁决"，不给出实施方案。

---

## 第一部分：`P1-WP-06` DeliveryManifest

### 0. 三层状态总览

| 层 | 状态 | 证据 |
| --- | --- | --- |
| 实现 | **零代码** | `grep -rl DeliveryManifest --include=*.py services/ apps/ workers/` 结果为空 |
| 数据 | **无表** | main 链迁移无 `delivery_manifests`；仅存于 `data/migrations/pending/feat-ownership/`（alembic 扫描范围外，未并入 main） |
| 契约 | 存在且较完整 | `action_registry.yaml:616-648` 三个动作；`object_schemas.schema.json` 有对象定义；`state_machines.yaml:329` 有状态机 |
| 授权 | **未闭合** | 见 1.3 |

关键判断：这不是"缺一个 API"。"未实现"的背后是契约内部不一致 + 授权链能力缺失，
两者都必须先解决，否则写出来的接口要么永远 403，要么放行不该放行的请求。

### 1. 职责边界（问题 1）

#### 1.1 契约声明的职责

| 动作 | 风险 | 允许主体 | 审批要求 |
| --- | --- | --- | --- |
| CREATE | MEDIUM | 交付服务 / 授权制片 | 仅生成 DRAFT 并绑定完整证据引用 |
| APPROVE | HIGH | 交付负责人 `+` 内部 QC / 权利职责 | Gate4、PictureLock、权利证据、终检报告齐备 |
| RELEASE | CRITICAL | 交付负责人 / 授权发行主体 | 只释放已 VALIDATED 的不可变版本 |

注意 `+` 与 `/` 的区别：`+` 是**会签**（须不同主体分别签署），`/` 是**择一**。

#### 1.2 运行时实测的席位解析

```
DELIVERY.MANIFEST.CREATE  -> (frozenset({'授权制片', '交付服务'}),)               # 单席位
DELIVERY.MANIFEST.APPROVE -> (frozenset({'交付负责人'}), frozenset({'内部 QC', '权利职责'}))  # 双席位
DELIVERY.MANIFEST.RELEASE -> (frozenset({'授权发行主体', '交付负责人'}),)         # 单席位
```

#### 1.3 授权链的实际结论

`services/identity_access/rbac.py:90-104`：多席位动作在**任何** Principal 下都会抛出

```
动作 DELIVERY.MANIFEST.APPROVE 要求 2 方会签（交付负责人 + 内部 QC/权利职责），
须由不同主体分别签署；当前授权链不支持多主体累积审批
```

这不是配置错误，是能力缺失——代码注释明确说明：不能退化成"某角色碰巧匹配就放行"，
那等于把会签静默降级为单人授权。

**因此 APPROVE 目前是一条必拒路径。** 即使补齐 API，也只能得到"永远 403"的死接口。

#### 1.4 另外两处授权瑕疵

- `授权发行主体` **不在** `principal_roles.yaml` 的 38 个角色键内 → RELEASE 的一个候选角色是死配置
  （另一候选 `交付负责人` 存在，故 RELEASE 仍可授权，但契约声明与角色表不一致）。
- 四个交付动作的 `allowed_role_keys` 均为空元组，全部依赖 `allowed_principals` 的中文描述句做兼容解析。
  `contract_check.py:363` 的校验只覆盖 `allowed_roles`，故此路径不受契约校验保护。

**性质**：授权缺口（会签能力）+ 契约瑕疵（角色键未收敛）。
**必须 Owner 裁决**：APPROVE 是否确需双人会签；若需要，会签机制属于基础设施还是交付域。

### 2. GateReadiness 作为释放前置（问题 2）

`services/qc_governance/service/gate_readiness.py:111` 的 `assert_release_ready()`：

- 行为正确：fail-closed，且一次列出**全部**未满足 gate（避免"修一个才看到下一个"）
- 抛出 `STATE_TRANSITION_DENIED`，detail 形如 `release-gate-blocked: gate_key=status, ...`

**调用点核查**：全仓仅 `tests/unit/test_gate_readiness.py:128` 一处。
**生产代码零调用。**

**性质**：承诺存在、执行缺失。当前"释放必须过 Gate"只是注释，不是约束。

### 3. 幂等性、并发与重复调用（问题 3）

| 要素 | 现状 |
| --- | --- |
| 幂等键 | 无。无表、无唯一约束、无 `Idempotency-Key` 约定 |
| 并发保护 | 无。无行锁、无版本条件更新 |
| 重复调用语义 | **无法表达**：schema 无 `version` 字段，Manifest 版本号无处存放 |

状态机 note 要求"每个 Manifest 版本不可变"，但对象模型没有版本标识——"同一版本只能释放一次"
这条不变量缺少落点。仓库内两个可参照先例分别解决其中一半：`AssetVersion` 有 `version`
（版本标识），`BudgetLedgerTransaction` 有 `idempotency_key`（重复调用去重）。
DeliveryManifest 两者皆无。

**性质**：契约缺口。幂等设计无法在缺少版本标识的前提下完成。

### 4. 不可变快照（问题 4）

状态机 note（`state_machines.yaml:337`）明确要求：

> 每个 Manifest 版本不可变；VALIDATED/RELEASED 需 Gate4 PASS、PictureLock、权利证据、
> 终检报告、规格和校验和齐备；源或规格变化标记 STALE；权利/安全撤销标记 REVOKED。

但对象 schema 的实际约束是：

| 检查 | 结果 |
| --- | --- |
| 八个业务字段 | `asset_refs` / `checksum` / `manifest_id` / `picture_lock_ref` / `qc_final_ref` / `rebuild_recipe` / `rights_evidence_refs` / `spec_ref` —— **全部非必填** |
| `required` 内容 | 仅 10 个信封字段（entity_id / status / audit_ref 等） |
| 版本字段 | 无 |

**后果**：一个"空 Manifest"（无资产、无校验和、无 Gate 引用）在 schema 层完全合法。
契约自己声明的 `negative_test_desc: '缺引用/哈希 Manifest 拒绝'`（ACT-DELIVERY-NEG-002）
在 schema 层无法成立——该约束只能由业务代码承担，而业务代码不存在。

**不可变性的既有设计线索**：`data/migrations/pending/feat-ownership/b0c9d8e7f6a5_ownership_repair_exception.py:131`
存在 append-only 守卫函数，注释写明"delivery_manifests 是 append-only 交付清单，禁止删除
（每个 Manifest 版本不可变…）"。该迁移**不在 main 链**，属未合并分支产物。

**性质**：契约缺口（必填集过弱、无版本标识）+ 实现缺口。

### 5. 释放失败、部分成功与重试（问题 5）

无代码，无契约。仓库存在可复用的既有机制，但**均未与交付语义对齐**：

- Outbox（`outbox_events` 分区表 + relay）：适合"释放后通知外部"这类最终一致动作
- 资产登记 Saga（`AssetService` 的 T0/T1/T2/T3 暂存-回执-写回）：适合"外部写成功但本地未落账"

需要先裁决的问题：释放是**单步终态**还是**多步 Saga**？"部分成功"在交付语境下指
（a）部分资产已上传、或（b）Manifest 已 RELEASED 但通知未送达？两者的补偿语义不同。

**性质**：语义未定义。此处若先写代码，等于用实现代替裁决。

### 6. 外部存储或交付目标失败时的一致性（问题 6）

与问题 5 同源。额外约束：`rights_evidence_refs` / `qc_final_ref` / `picture_lock_ref`
指向的外部对象若在释放后被撤销（Rights 标记 REVOKED、QC 报告被 supersede），
已 RELEASED 的 Manifest 应如何处理？

状态机给了 `REVOKED` 状态，但**没有从 RELEASED 出发的迁移边**（见 7.2）。
这直接决定"已交付内容能否被撤回"，属产品与合规裁决，不是工程细节。

### 7. 契约内部矛盾（本轮新增发现）

#### 7.1 APPROVE 动作在状态机里不存在

- 动作表有 `DELIVERY.MANIFEST.APPROVE`（HIGH，会签）
- 状态机 `allowed_states: [DRAFT, INVALID, RELEASED, REVOKED, STALE, SUPERSEDED, VALIDATED, VALIDATING]`
- `transitions` 只有三条：`DRAFT→VALIDATING`、`VALIDATING→VALIDATED`、`VALIDATED→RELEASED`

**没有 `APPROVED` 状态，也没有 `VALIDATED→APPROVED` 边。** 那么 APPROVE 动作产出什么？
它是否等价于 `VALIDATING→VALIDATED`？若是，动作名与状态名不一致；若不是，状态缺失。

#### 7.2 四个状态不可达

`INVALID` / `REVOKED` / `STALE` / `SUPERSEDED` 没有任何入边。note 描述了触发条件
（源或规格变化→STALE、权利撤销→REVOKED），但状态机无法表达这些迁移。

**后果**：STALE 传播（`status_layers.yaml:70-74` 登记为 `DELIVERY_STALE`）在交付对象上
不可执行。这与"源变化必须让 Manifest 重新核验"的治理意图直接冲突。

#### 7.3 权威来源标注存疑

状态机 `authoritative_source: 31.5 社区对象状态机最终定义`，但内容（Gate4、PictureLock、
终检报告）明显属交付域，不像社区对象章节。**可能是标注错误，也可能源文档确实合章**——
由于基线文档不在仓库内，本轮无法判定，需 Owner 核对原文。

### 8. `P1-WP-06` 待裁决清单

| # | 问题 | 性质 | 裁决方 |
| --- | --- | --- | --- |
| D-1 | APPROVE 是否确需双人会签？会签机制归基础设施还是交付域？ | 授权架构 | Owner + 架构 |
| D-2 | APPROVE 动作对应哪个状态？是否需要 `APPROVED` 态？ | 契约 | Owner |
| D-3 | Manifest 版本标识用什么表达（`version` 字段 / `manifest_id` + `entity_version`）？ | 契约 | Owner |
| D-4 | 八个业务字段哪些必须非空？schema 是否承担该约束？ | 契约 | Owner |
| D-5 | 释放是单步终态还是 Saga？"部分成功"指哪种情形？ | 语义 | Owner |
| D-6 | RELEASED 后能否撤回？`REVOKED` 是否允许从 `RELEASED` 进入？ | 合规 | Owner |
| D-7 | STALE / REVOKED / SUPERSEDED / INVALID 的迁移边如何定义？ | 契约 | Owner |
| D-8 | `authoritative_source: 31.5` 是否为错标？ | 文档 | Owner |

**在本清单裁决前，不建议实现 `DELIVERY.MANIFEST.*` 的任何动作。**
理由已在 1.3 与 4 中证明：先写接口会同时撞上"必拒的授权"与"无约束的 schema"。

---

## 第二部分：`P1-WP-02` ScriptRevision 契约

### 1. 正文在系统里没有载体（问题 1、2）

三层一致缺失，不是契约滞后于实现：

| 层 | 业务字段 | 证据 |
| --- | --- | --- |
| 契约 | `project_id` / `episode_ref` / `title` / `requested_by` | `object_schemas.schema.json` → `ScriptRevision`（14 属性 = 10 信封 + 4 业务） |
| ORM | 同上四列 | `services/project_planning/repository/orm.py:150-154` |
| DB | 同上四列 | 迁移建表 `script_revisions` |

无 `content` / `text` / `file_ref` / `locator` / `sha256` / `source` / `import_ref`。

**API 层**：`ImportScriptRequest` 仅含 `project_id` / `episode_ref` / `title` / `entity_id`
（`services/project_planning/api/script_routes.py:44-50`）。

**结论**：当前 `SCRIPT.IMPORT` 实际"导入"的是**一个标题**。这不是实现程度问题，
是对象模型没有存放正文的位置。两种候选路线（正文入对象 / 受控文件引用）**都未被选择**，
所以不存在"实现不完整"，只存在"契约未裁决"。

参照：仓库已有 `ArtifactManifest`（`locator` + `sha256` + `media_type` + `attempt_id` 均必填），
说明"受控文件引用"这一模式在本仓库有成熟先例，但剧本未采用。

### 2. 唯一权威来源无法确定（问题 3）

对象上没有任何来源字段，因此无法回答"这段正文的权威副本在哪"。对照 `ShotRevision`：

| 对象 | 正文/描述 | 溯源 | 版本链 |
| --- | --- | --- | --- |
| `ShotRevision` | `description`（必填） | `provenance`、`source_draft_ref`、`change_origin`、`change_summary`、`changed_fields` | `revision_no`（必填）、`supersedes_shot_revision_id` |
| `ScriptRevision` | **无** | **无** | **无**（`entity_version` 是信封版本，非修订序号） |

同一仓库内，**下游**（镜头）的内容与溯源模型完整，**上游**（剧本）反而没有。
这不是一致性取舍，是建模遗漏。

### 3. 修订版本与原始文件绑定（问题 4）

- 无 `revision_no` → 无法排序修订
- 无 `supersedes_script_revision_id` → `SUPERSEDED` 状态**无法追溯到前驱**
- 唯一索引 `ux_script_active_version`（`project_id, episode_ref` where `status <> 'SUPERSEDED'`）
  只保证"最多一个活跃版本"，**不表达取代关系**

**后果**：状态机允许 `DRAFT→SUPERSEDED`、`LOCKED→SUPERSEDED`、`LOCK_PENDING→SUPERSEDED`，
但事实落库后无法回答"谁取代了谁"。审计链在此处断开。

### 4. 导入、校验、版本冻结与审计的一致性（问题 5）

#### 4.1 契约要求校验对象上不存在的属性

`SCRIPT.IMPORT` 的 `approval_requirement`：

> 检查项目写权限、**文件安全**与**导入来源**。

但 `ScriptRevision` 既无文件字段也无来源字段。**该审批要求无法被执行**——
不是没实现，是无处着手。这是契约自相矛盾的实例。

#### 4.2 状态机本身尚未完成复核登记

`state_machines.yaml:707-733`：

```
registration_status: PENDING_PHASE1_REVIEW
source_kind: text_authority_only
note: ... 主文档未为 ScriptRevision 单列权威状态机，此条目属 Phase 1 主链第二环
      「剧本导入」实现所需的新增建模，遵循 31.11 启用前复核补登。
```

**这是本轮最重要的制度性证据**：剧本修订的状态机是从实现**倒推补登**的，且复核未完成。
它解释了字段为何缺失——先有代码、后补契约，补登时只登记了已实现的字段。

#### 4.3 状态机 note 引用了 schema 不存在的字段

note 描述两步锁定："批准人（**`approved_by`**）批准 LOCK_PENDING→LOCKED"。
但 `ScriptRevision` schema 与 ORM 均无 `approved_by`，只有 `requested_by`。

**后果**：职责分离（申请人 ≠ 批准人）在数据上无批准人可比对。需确认运行时是否从
Principal 临时取用而未落库——若是，则"谁批准过"不可审计。

#### 4.4 负向测试台账遗漏

- 动作 `SCRIPT.IMPORT` 声明 `negative_test_id: ACT-SCRIPT-NEG-001`（"越权导入拒绝"）
- 该 ID **既不在** `negative_test_binding.yaml` 的 `bindings`，**也不在** `uncovered`

按台账自身规则（`negative_test_binding.yaml:2`）："未覆盖项必须显式登记 uncovered，
禁止用'契约 PASS'冒充'负向用例存在'"。此项违反了台账的自我约束。

同类情况：`ACT-DELIVERY-NEG-002`（MANIFEST.CREATE）同样两边皆无。

### 5. 上游断链：锚点无处可锚

`ShotRevision` 的必填字段包含：

- `basis_script_revision_id` — 指向所依据的剧本修订
- `script_anchors` — 剧本内的定位锚点（JSONB 存储，`orm.py:355`）

但被指向的 `ScriptRevision` 没有正文。`script_anchors` 因此只能校验"这个字段存在"
（`shot_draft_service.py:81` 将其列入 `_SPEC_REQUIRED_JSON` 做必填检查），
**无法校验锚点是否真的落在剧本内**。

这是跨对象的逻辑缺口：镜头声明的剧本依据，无法回溯到可验证的文本位置。

### 6. `P1-WP-02` 待裁决清单

| # | 问题 | 性质 | 裁决方 |
| --- | --- | --- | --- |
| S-1 | 剧本正文进入 `ScriptRevision`，还是走受控文件引用（如 `ArtifactManifest` 模式）？ | 存储模型 | Owner |
| S-2 | 若走文件引用，正文副本存哪、由谁管理生命周期、哈希如何登记？ | 存储模型 | Owner |
| S-3 | 正文的**唯一权威来源**如何定义（对象内正文 / 外部对象 / 两者主从）？ | 数据治理 | Owner |
| S-4 | 修订序号与取代链如何表达（`revision_no` + `supersedes` 是否照搬 `ShotRevision`）？ | 契约 | Owner |
| S-5 | 原始文件与修订版本如何绑定（一文件多修订 / 一修订一文件）？ | 契约 | Owner |
| S-6 | 导入时的"文件安全"检查指什么（类型/大小/病毒/来源域）？ | 安全 | Owner + 安全 |
| S-7 | `approved_by` 是否落库？职责分离证据如何可审计？ | 契约 | Owner |
| S-8 | `ScriptRevision` 状态机何时完成 `PENDING_PHASE1_REVIEW` 复核？ | 治理 | Owner |
| S-9 | `ACT-SCRIPT-NEG-001` 是补测试还是登记 uncovered？ | 治理 | 工程 |

**S-1 是其余各项的前置**：不先确定正文载体，S-2～S-5 都无从定义。

---

## 第三部分：本轮未覆盖

以下项目本轮**未取证**，不得据本文推断其状态：

| 项目 | 原因 |
| --- | --- |
| `P1-WP-03` ShotVisualPlan / ConstraintPack 绑定 | 不在本轮授权范围 |
| `P1-WP-04` 真实生成与资产入库 | 同上 |
| `P1-WP-05` 核心 QC 与人工 Gate | 同上 |
| `P1-WP-07` 完整 E2E | 同上 |
| `P1-WP-08` 目标环境 E3/E2/E1/E4 | 同上 |
| Rights Governance 实现 | 仅确认 `services/rights_governance/` 无实现，未深入 |
| `31.5` 基线原文 | 文档不在仓库内，7.3 的标注存疑无法裁定 |

---

## 第四部分：证据复跑命令

```bash
# 实现状态
grep -rl DeliveryManifest --include=*.py services/ apps/ workers/   # 应为空
grep -rn "delivery_manifests" --include=*.py data/migrations/versions/  # 应为空

# 授权席位（实测，非推断）
python -c "
from services.identity_access.action_registry import principal_seats
for k in ('DELIVERY.MANIFEST.CREATE','DELIVERY.MANIFEST.APPROVE','DELIVERY.MANIFEST.RELEASE'):
    print(k, '->', principal_seats(k))
"

# 释放准入的调用点（应只有测试）
grep -rn "assert_release_ready" --include=*.py . | grep -v "def assert_release_ready"

# 剧本字段（契约 / ORM / API 三层）
python -c "
import json
d=json.load(open('contracts/schemas/object_schemas.schema.json',encoding='utf-8'))
print(list(d['definitions']['ScriptRevision']['properties']))
"
```

未通过任何门禁的结论不在本文出现；凡本文标注为"实测"的，均可用上述命令在本机复现。
