# P1-WP-03 只读补证：迁移链闭合、B-5 最小列集、B-4 影响面

> **性质**：只读补证。回应 Owner 在 B-3=甲 裁决中设定的「迁移链必须闭合」门槛，并交付 B-5、B-4 的两份实施前映射。
> **边界**：未连接数据库、未执行迁移、未修改任何代码 / 契约 / 迁移 / 授权矩阵 / 测试。未提交、未开 PR。
> **基准**：`main @ 7d074c3`（与冻结交付包一致）。
> **上游裁决**：`docs/audits/2026-12-05-owner-rulings.md` v1.1（B-2=C、B-6=A、B-1=B、B-3=D→列集甲、B-5=A、B-4=B）。

---

## 1. 迁移链核验

### 1.1 结论（先看这段）

**门槛通过。** `uq_projects_entity_tenant` 由已合并迁移链创建，位置在被它支撑的两条归属外键**之前**，链顺序自洽：

| 事实 | 值 |
|---|---|
| 当前 head | `d2c3b4a5f6e7`（单一 head） |
| CI 期望 head | `d2c3b4a5f6e7`（`.github/workflows/ci.yml:259-272` 断言相等） |
| 有效链长度 | 66 个 revision |
| `pending/` 是否参与 `upgrade head` | **不参与**（见 §1.5） |
| 目标唯一键来源 | `b3c4d5e6f7a8`（链序 #29） |
| 引用它的第一条外键 | `d7e8f9a0b1c2`（#38）——晚于 #29 |
| 引用它的第二条外键 | `c9d0e1f2a3b4`（#48）——晚于 #29 |

因此**不需要暂停 B-3 实施**，也不需要退回三列或应用层检查。

### 1.2 有效链上的关键节点

序号由 `alembic history` 的完整链倒排得出（#1 为 base 后第一个，#66 为 head）。

| 序 | revision | 该版本做了什么 | 与本议题的关系 |
|---|---|---|---|
| #6 | `8f2a1b3c4d5e` | `tenant_id` + RLS 首建（`_TABLES = ("projects","episodes","script_revisions")`，`:41`） | `projects.tenant_id` 从此存在 |
| #28 | `d2e3f4a5b6c7` | `uq_organizations_owner_tenant` + `projects` 组织复合外键 | 先例：为复合外键显式补「逻辑冗余」唯一键 |
| **#29** | **`b3c4d5e6f7a8`** | **`uq_projects_entity_tenant (entity_id, tenant_id)`**（`:86-92`）+ `asset_versions` 归属 | **本议题的目标唯一键在此创建** |
| #35 | `a13b0c1d2e3f` | `shot_revisions` / `shots` / `scenes` 运行时表 | 修订表定义（含 `constraint_pack_id` 可空列） |
| #37 | `c3d4e5f6a7b8` | `shot_specs` 运行时表 | 生成域当前唯一可跨域读的对象 |
| #38 | `d7e8f9a0b1c2` | `constraint_packs` + `fk_constraint_packs_project_tenant`（`:277-285`） | 第一条使用目标唯一键的外键 |
| #48 | `c9d0e1f2a3b4` | 13 张域表补 `fk_<table>_project_tenant`，含 `shot_revisions`（`:105`） | 第二条使用目标唯一键的外键 |
| #66 | `d2c3b4a5f6e7` | `generation_specs` 内容结构版本列（R47 P0-1） | 当前 head |

**顺序正确性**：唯一键在 #29，两条外键分别在 #38、#48，均在之后。PG 建外键时目标列必须被 UNIQUE 精确覆盖，链序满足该前提。

### 1.3 两条归属外键的实际建法

| 外键 | 建法 | 是否 VALIDATE |
|---|---|---|
| `fk_constraint_packs_project_tenant` | 建表内联 `sa.ForeignKeyConstraint(["project_id","tenant_id"], [projects.entity_id, projects.tenant_id])`（`d7e8f9a0b1c2:278-285`） | 建表即校验（新表） |
| `fk_shot_revisions_project_tenant` | 原生 `ALTER TABLE ... ADD CONSTRAINT ... NOT VALID` 后 `ALTER TABLE ... VALIDATE CONSTRAINT`（`c9d0e1f2a3b4:122-155`） | **是**，`VALIDATE` 不吞异常、不降级为警告 |

两条都是 `(project_id, tenant_id) → project_planning.projects(entity_id, tenant_id)`，与 §1.2 #29 的唯一键列集一致。

### 1.4 目标唯一键的定义

```python
# data/migrations/versions/b3c4d5e6f7a8_asset_project_ownership.py:85-92
op.create_unique_constraint(
    PROJECT_TENANT_UNIQUE,          # "uq_projects_entity_tenant"（:60）
    "projects",
    ["entity_id", "tenant_id"],
    schema=PROJECT_SCHEMA,
)
```

列顺序为 `(entity_id, tenant_id)`；两条外键的引用列写作 `(entity_id, tenant_id)`，同序同名。PG 对外键引用列按**列集**匹配唯一约束，与声明顺序无关，此处两者一致，无歧义。

### 1.5 `data/migrations/pending/` 为何不参与

`alembic.ini` 只设 `script_location = %(here)s/data/migrations`（`:8`），未设 `version_locations`（`:48` 为注释示例），`env.py` 也无改写。因此版本扫描范围即 `data/migrations/versions/`，`pending/` 不在其中。

该目录自带说明（`pending/feat-ownership/README.md` 首段）：

> **2026-11-26 处置结论：不合并，保留为历史设计存档。** 本目录的 15 个迁移源**不会**进入 main 链，`versions/` 也不得复制它们。…… 本目录仍在 alembic 扫描范围之外，不参与 `alembic upgrade head`。

其中第三条理由正是「`d2e3f4a5b6c7`、`f8a9b0c1d2e3` 两个 revision id 与 main 链撞车」。实测确认撞车存在：

| 位置 | 文件 | revision |
|---|---|---|
| `versions/` | `d2e3f4a5b6c7_organization_tenant_ownership_fk.py` | `d2e3f4a5b6c7` |
| `pending/feat-ownership/` | `d2e3f4a5b6c7_repair_role_grants.py` | `d2e3f4a5b6c7` |

同 id 不同文件，但因 `pending/` 不被扫描，运行期无冲突；也不会出现「同一 revision 被执行两次」。

### 1.6 更正：我上一轮的一处错误结论

上一轮我在对话中称「`uq_projects_entity_tenant` 的创建语句位于 `data/migrations/pending/`，不在已合并链中」。**该结论错误。**

- **错因**：我用 `grep -rn "uq_projects_entity_tenant" --include=*.py .` 全仓搜索，结果按路径排序，`data/migrations/pending/` 排在 `data/migrations/versions/` 之前，前几条命中全来自 pending，我未逐条核完就下了结论。
- **事实**：`versions/b3c4d5e6f7a8:86-92` 就是创建处（§1.4），pending 里的 `a9b8c7d6e5f4:239-245` 是那条已废弃分支的**另一份**、带 catalog 前置检查的等价语句。
- **已生效文档是否受影响**：**否**。裁决记录 v1.1 的 §5-T1 引用的是 `b3c4d5e6f7a8:86-92`（正确来源），并未采纳 pending 说法。错误只出现在对话正文，未污染交付物。
- **教训**：跨目录全仓 grep 的首条命中不等于唯一来源；涉及迁移归属的结论必须落到 `alembic history` 的链序上验证。

这也是 Owner 要求「消除矛盾」的价值所在——若采纳了那个错误结论，本轮会误判为「归属链未生效」，进而错误地退回三列或暂停实施。

### 1.7 门槛判定

| 门槛项 | 结果 |
|---|---|
| 目标唯一约束在有效链中 | **是**（#29） |
| 两条归属外键由 `upgrade head` 建立 | **是**（#38 建表内联、#48 显式 ALTER + VALIDATE） |
| 链序成立（唯一键先于外键） | **是**（29 < 38、48） |
| 仅存在于 pending / 设计文档 | **否** |
| head 与 CI 期望一致 | **是**（`d2c3b4a5f6e7`） |

**结论：甲（二列复合外键）的前置门槛已满足，可进入实施设计。** 但本记录不构成实施授权。

---

## 2. B-5 最小列集映射

### 2.1 口径

B-5=A 的实施要求第 3 条：「最小列集由实施前的契约映射确定，不在此处臆造字段清单」。本节按契约 `definitions.ConstraintPack` 的 **22 个字段**逐字段映射，并补一个契约未列出的库列 `tenant_id`，共 **23 项**核算。

判定分四类：

- **必需**：B-1=B 或 B-4=B 已裁决的校验需要，缺一即无法实现；
- **延后**：语义属于 B-7 接入层（尚未裁决），本轮**不得授出**；
- **不授（领域）**：与已裁决校验无关；
- **不授（信封）**：实体信封元数据，生成域无消费理由。

**重要前提**：下表的「消费位置」绝大多数**目前并不存在**。审计已证明生成域对 `constraint_packs` 零引用，因此必需字段的消费点是**本轮裁决要求新建**的，不是「已有代码在等这些列」。这一点必须在实施设计中写明，否则容易被误读为「授权到位就自动成立」。

### 2.2 逐字段映射

| 字段 | 用途 | 消费位置（现状） | 本轮结论 |
|---|---|---|---|
| `entity_id` | 版本行身份；`GenerationSpec` 冻结的引用目标 | **无**（新增：派生时写入身份域） | **必需** |
| `tenant_id` | 作用域与跨租户拒绝；RLS 与显式谓词 | **无**（新增：派生时置会话作用域） | **必需** |
| `project_id` | 同项目校验（B-2=C 不变式第 2 项） | **无**（新增：与 `ShotRevision.project_id` 比对） | **必需** |
| `status` | 绑定准入：必须 `ACTIVE` | **无**（新增：派生时校验） | **必需** |
| `applicability` | 绑定准入：必须 `APPLICABLE` | **无**（新增：派生时校验） | **必需** |
| `version` | 版本确定性旁证、审计可读 | **无**（新增：写入 spec 的身份域或审计串） | **必需** |
| `constraint_pack_id` | 逻辑包标识，追溯「哪个包的第几版」 | **无**（新增：审计/日志） | **必需** |
| `constraints` | 约束条目正文（八字段条目数组） | **无** | **延后**（B-7 接入层） |
| `locked_dimensions` | 锁定维度集合 | **无** | **延后**（B-7 接入层） |
| `shot_ids` | 包作用的镜头集合 | 仅包自身创建时的归属触发器（`d7e8f9a0b1c2:200-235`），生成域零消费 | 不授（领域） |
| `shot_group_ids` | 镜头组集合 | 无 | 不授（领域） |
| `scene_id` | 场次归属 | 无 | 不授（领域） |
| `source_previz_revision` | 来源预览版本引用 | 无 | 不授（领域） |
| `approved_by` | 审批人 | 无 | 不授（领域） |
| `approved_at` | 审批时间 | 无 | 不授（领域） |
| `entity_type` | 信封元数据 | 无 | 不授（信封） |
| `schema_version` | 信封元数据 | 无 | 不授（信封） |
| `entity_version` | 信封元数据 | 无 | 不授（信封） |
| `owner_module` | 信封元数据 | 无 | 不授（信封） |
| `created_at` | 信封元数据 | 无 | 不授（信封） |
| `created_by` | 信封元数据 | 无 | 不授（信封） |
| `updated_at` | 信封元数据 | 无 | 不授（信封） |
| `audit_ref` | 信封元数据 | 无 | 不授（信封） |

核算：必需 7 + 延后 2 + 不授（领域）6 + 不授（信封）8 = **23**（契约 22 字段全覆盖 + 库列 `tenant_id`）。

### 2.3 授权语句的预期形态（示意，不执行）

与现有 `shot_specs` 跨域条目同构，应落在 `DOMAIN_GRANTS[PRODUCTION_PLANNING]` 块内（现条目位于 `packages/shared/db_grants.py:446-464`）：

```python
_grant(
    PROJECT_PLANNING,                  # 他域（约束包属主）
    "constraint_packs",
    "SELECT",
    "跨域只读（B-5=A）：GENERATION.REQUEST 派生 GenerationSpec 时读取"
    "约束包版本行的身份与准入列，核对同项目/同租户/ACTIVE/APPLICABLE；不写约束包。",
    source="cross_domain",
    columns=(
        "applicability",
        "constraint_pack_id",
        "entity_id",
        "project_id",
        "status",
        "tenant_id",
        "version",
    ),
),
```

列清单按字母序排列，与 `shot_specs` 条目的现有风格一致（`db_grants.py:453-464`）。

### 2.4 最小集的两个已知代价

1. **B-7 接入层将需要第二次授权变更。** 若 B-7 最终决定 `constraints` / `locked_dimensions` 进入提示词或生成参数，届时须再追加两列。这是「最小化」的显式代价，不是遗漏：现在授出等于在 B-7 未裁决前预先扩大跨域读面。
2. **镜头范围缺口（新发现）。** 七个必需列中不含 `shot_ids`，因此在「同一项目 + `ACTIVE` + `APPLICABLE`」三项之外，**没有任何裁决要求校验「该包是否覆盖本镜头」**。现有库层触发器只保证 `constraint_packs.shot_ids` 指向同项目镜头（`d7e8f9a0b1c2:200-235`），不保证「被绑定修订所属镜头在 `shot_ids` 内」。这意味着同项目内 A 镜头的包可以绑到 B 镜头的修订上，三层校验（领域/库/触发器）都不拦。

   该缺口不在 B-1/B-2/B-3/B-4 任何一条裁决的范围内，**不构成对已生效裁决的异议**，仅作为待裁决事项登记（§4-D1）。

---

## 3. B-4 影响面矩阵

### 3.1 结论

**当前 Worker 不存在任何约束包状态检查，因此 B-4=B 与现有实现不冲突——它是被现状「默认满足」的。** B-4=B 的实施成本集中在两处**新增**校验（新绑定、新规格派生），**执行期零改动**。

这一点必须讲清楚：B-4=B 不是「改掉某个现有行为」，而是「把现有的缺失确认成目标语义，并在上游两处补上准入」。

### 3.2 五场景矩阵

| 场景 | 入口与代码位置 | 当前实际行为 | 与 B-4=B 判定 | 现有测试位 |
|---|---|---|---|---|
| **新绑定** | `SHOT.REVISION.CONFIRM` → `POST /shot-drafts/{entity_id}/confirm`（`shot_planning_routes.py:413`、`:429`），请求体 `constraint_pack_id: Field(max_length=64)`（`:685`），落库 `:741` | 只把字符串写进 `shot_revisions.constraint_pack_id`；**不校验包是否存在、状态、适用性、项目、租户** | 不冲突，但**需新增**准入校验 | `tests/unit/test_shot_revision_contract.py`、`test_constraint_pack_boundaries.py` |
| **新规格派生** | `GENERATION.REQUEST` → `POST /generation-tasks`（`generation_routes.py`）→ `request_generation`（`generation_service.py:92`）→ `_derive_spec`（`:274`）→ `derive_spec`（`generation_spec.py:468`） | `constraint_snapshot_id` 由请求体传入（`generation_service.py:100/197/220/249`），**不读包、不校验** | 不冲突，但**需新增**：改为从 `ShotRevision` 派生 + 读包准入 | `tests/integration/test_generation_spec_pg.py`、`tests/unit/test_generation_request_contract.py` |
| **已冻结未执行** | 任务态 `REQUESTED`（`enums.py:23`）；规格 `NO_LIFECYCLE` 写入即冻结（`generation_spec.py:248`） | 无任何包状态复核；规格无 UPDATE 路径 | **一致**（放行，不自动作废） | `test_generation_spec_identity_integrity.py` |
| **执行中** | `GENERATION.PROCESS` → `POST /generation-tasks/{entity_id}/lease`（含 renew/release/finish，`action_implementations.yaml:181-189`）→ `RepositorySpecResolver.resolve`（`spec_resolver.py:69`），第 5 步 `:121-147` | 只复核三件事：ShotSpec 仍 `LOCKED`、仍是规格绑定的那一份、双哈希未变（`verify_content_hashes`）；**不读 `constraint_packs`** | **一致**（放行，不中断） | `tests/integration/test_generation_spec_resolver_pg.py` |
| **已完成** | `SUCCEEDED` / `FAILED` / `AWAITING_ASSET_REGISTRATION`（`enums.py:25-29`），资产登记 Saga（`e1f2a3b4c5d6`） | 无包引用 | **一致**，且 B-4 明确不追溯产物与交付 | `test_generation_worker.py`、`test_asset_registration_*` |

### 3.3 实施时唯一需要在执行期动的地方（且应明确不动）

`spec_resolver.py:121-147` 是执行期唯一的复核点。按 B-4=B：

- **不得**在此处新增「包状态已撤销则拒绝」；
- **可以**保持现状（完全不读包）；
- 若未来需要「紧急阻断已冻结任务」，Owner 已声明那是**新的安全与合规决策**，不是本项的延伸。

建议在实施设计中把这一条写成显式约束条款，并在 `spec_resolver` 的注释里留下「此处刻意不复核约束包状态，理由见 B-4=B」——否则下一次审计会把它重新记为「缺失」。

---

## 4. 待 Owner 处理事项

| 编号 | 事项 | 性质 | 是否阻塞实施 |
|---|---|---|---|
| **D1** | 镜头范围缺口：无任何裁决要求校验「被绑定包覆盖本镜头所属 shot」。同行内 A 镜头的包可绑到 B 镜头的修订 | 待裁决（可能属 B-7 或独立项）；本记录只登记，不建议方案 | 不阻塞 B-1/B-3/B-5/B-4 的实施设计；影响「绑定是否有意义」 |
| **D2** | B-7 接入层裁决：决定 `constraints` / `locked_dimensions` 是否入提示词或生成参数 | 待裁决 | 阻塞 B-5 授权矩阵的**最终**列集（可分两次授权，见 §2.4-1） |
| **D3** | 实施授权：本记录仍不构成任何授权 | — | **阻塞一切编码与迁移** |

**D1 的严重性说明**：它不会让库拒绝写入，也不会让 Worker 报错，因此属于「静默错误」类缺口——审计最容易漏、上线后最难查。若 Owner 认为它应并入 Phase 1，请单独立项；若认为可推后，建议在 ADR 中登记为已知残余风险，避免第三次审计重复发现。

---

## 5. 本次补证的范围与未取证项

**已取证（静态）**：迁移链 66 版本次序、head 与 CI 断言一致、目标唯一键来源与定义、两条归属外键的建法与 `VALIDATE` 状态、`pending/` 不参与实证、`ConstraintPack` 22 字段全量映射、四处生成相关入口的当前行为、五类任务状态的代码位置。

**未取证（需库或需运行）**：
1. 真实库中 `uq_projects_entity_tenant` 与两条外键的 `pg_constraint.convalidated` 实际值——本记录依据的是迁移脚本语义，不是 catalog 实测。
2. 存量数据是否存在 `applicability='BOUND'` 且版本引用为空的 `shot_revisions` 行（裁决记录 §5.4-1 同一项）。
3. 未运行 `alembic upgrade head`，未跑任何测试。

以上三项均须在有库环境、且获得实施授权后执行，不得以本记录替代。

---

## 6. 修订记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0 | 2026-12-05 | 首版。交付三项：① 迁移链闭合核验（含对上一轮 pending 误判的更正，§1.6）；② B-5 最小列集 23 项全量映射与示意授权语句；③ B-4 五场景影响面矩阵，结论为「执行期零改动、上游两处新增校验」。附 D1（镜头范围缺口）作为新登记待裁事项。未连接数据库、未执行迁移、未改任何代码 |

