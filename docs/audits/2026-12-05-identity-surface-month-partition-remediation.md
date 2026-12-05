# 身份面比对月度分区误报：整改审计记录

**基线**：`main` @ `9f2af388`（PR #83）
**范围**：PR #85（治理脚本比对口径修复）+ PR #84（R47 WP-01～WP-03，rebase 复验）
**结论**：整改通过。两个 PR 均已合并，`main` CI 全绿，冻结基线与迁移历史未被修改。
**未证明**：本记录不构成 V2.0.5 Phase 1 生产闭环，也不构成 ADR-R48 目标环境（E3/E2/E1/E4）验收结论。

---

## 一、原始故障

### 1.1 现象

`tests/integration/test_identity_surface_pg.py::test_live_surface_matches_baseline`
在 PR #84 的 CI 中失败，报 10 条差异，全部落在 `outbox_events` 的月度分区行与分区索引行上。
同一条用例在 11/29 那轮 `main` 上是绿的，12/05 变红，且未伴随任何身份面定义变更。

### 1.2 根因链（可逐跳复核）

| 环节 | 证据位置 | 事实 |
| --- | --- | --- |
| 分区由迁移动态建 | `data/migrations/versions/f6a7b8c9d1e2_partition_outbox_events.py:124` | `_month_range()` 以 `datetime.now(UTC)` 为锚（`:131`），窗口为「本月起点 → 本月 + 2 个月」 |
| 逐月循环建子分区 | 同文件 `:149-153` | `lower, upper = _month_range()` 后 `while month < upper` 逐月 `CREATE TABLE ... PARTITION OF` |
| 名称随建库月份漂移 | 推论 | 11 月建库 → `y202611` / `y202612`；12 月建库 → `y202612` / `y202701` |
| 基线冻结在 11 月 | `data/migrations/identity_surface_baseline.json` | 分区名集合为 `{outbox.outbox_events_y202611, outbox.outbox_events_y202612}`（实测 2 项） |
| 比对按名称做集合差 | 原 `scripts/dump_identity_surface.py` 的 `diff()` | `{json.dumps(row)}` 集合相减 → 名称不同即判为差异 |

**结论**：这是比对口径缺陷，不是身份面漂移。只要集群按当前月份重建，每月 1 号必然红一次。
11/29 能绿，是因为当时建库月份与基线月份恰好重叠，属偶然一致。

### 1.3 为什么不重生成基线

基线是「迁移链重建后身份面必须仍然等于它」的存档，是治理契约。
让它跟随活库月份滚动，等于用现状改写判据——此后任何真实放宽都可以用「重拍一次基线」抹平。
因此修复对象只能是比对视图，不是基线。

---

## 二、修复设计（PR #85）

三个设计点共同决定「消除误报」与「保留检测能力」不冲突。

### 2.1 名称折叠，仅作用于比较视图

`scripts/dump_identity_surface.py:327` `_month_partition_map()`：

- 同一父表的月度子分区 → `父表#month`（如 `outbox.outbox_events#month`）。
- 挂在分区上的派生对象（`_pkey`、`_aggregate_id_idx` 等，名字为分区名 + 后缀）一并折叠
  ——它们同样随分区逐月重建，但授权与属主必须逐条对上。
- **父表不在快照里的 `foo_y202601` 不折叠**：它只是普通表名，折叠会把无关对象误并。
- 折叠只发生在 `diff()` 的比较键上（`:436-437`），不改写快照、不改写库对象、不触碰基线。

### 2.2 集合 → 多重集

`diff()` 改用 `collections.Counter` 而非 `set`：

- 折叠抹平月份名，但同类行的**数量**仍参与比较。
- 少建一个分区、多建一个分区、某个分区多一条授权，都会因计数不等而报出。
- 若沿用集合，两个同内容分区塌缩成一个时会被静默放过——这是 2.1 若单独实施会引入的漏洞。

### 2.3 边界自洽校验

折叠后「名字写 12 月、边界覆盖 11 月」看不出来。因此：

- 快照新增 `partition_bounds`（`pg_get_expr(relpartbound, oid)`，`:296`、`:270`）。
- `_partition_bound_problems()`（`:391`）校验：名字月份 = 下界月份，上界 = 次月 1 日。
- **表达式无法解析时判为差异，不静默跳过**。
- 该段**不进入层比对**，仅在 `diff()` 末尾对左右两侧分别做自洽校验（`:442-443`）。
  因此基线里没有这一段也不影响比对——这是「不需要重生成基线」的技术前提。

---

## 三、测试证据

`tests/unit/test_dump_identity_surface.py`：既有 5 项 + 本轮新增 10 项 = **累计 15 项**。

| 验收要求 | 对应用例 | 结果 |
| --- | --- | --- |
| 2026-11 与 2026-12 不误报 | `test_month_rollover_within_same_year_is_not_drift` | 通过 |
| 2026-12 与 2027-01 跨年不误报 | `test_month_rollover_across_year_is_not_drift` | 通过 |
| 同月真实结构变化必须报错 | `test_same_month_structural_change_is_drift` | 通过 |
| 缺少一个月度分区必须报错 | `test_missing_month_partition_is_drift` | 通过 |
| 分区边界错误必须报错 | `test_wrong_partition_bound_is_drift` | 通过 |
| 边界表达式不可解析必须报错 | `test_unparsable_partition_bound_is_drift` | 通过 |
| 非月度分区变化保持原语义 | `test_default_partition_change_keeps_original_semantics` | 通过 |
| 分区索引增减必须报错 | `test_partition_indexes_fold_with_their_partition`、`test_partition_index_shape_change_is_drift` | 通过 |
| 父表缺失不得误折叠 | `test_partition_without_parent_is_left_alone` | 通过 |
| 既有双向比对能力不退化 | `test_diff_reports_both_directions`、`test_diff_detects_extra_privilege_only_on_right`、`test_diff_equal_payloads` | 通过 |

---

## 四、真实 PostgreSQL 复验

环境：本机 PostgreSQL 16.15，临时集群端口 15444，`lc_messages='C'`。
库状态：`a9b0c1d2e3f4`（PR #85 合并时的 `main` 迁移头），执行 `alembic upgrade head` 升至
`d2c3b4a5f6e7`（PR #84 新增迁移）。

```bash
# start → 迁移 → 测试 → stop 必须同一条命令：临时 PG 进程会在 shell 退出后被回收
pg_ctl -D "$DATA" -o "-p 15444" start
python -m alembic upgrade head
python -m pytest tests/unit/test_dump_identity_surface.py \
                 tests/integration/test_identity_surface_pg.py -q
pg_ctl -D "$DATA" stop -m fast
```

实测输出：

```
Running upgrade a9b0c1d2e3f4 -> d2c3b4a5f6e7, R47 P0-1：为 generation_specs 增加内容结构版本列
................                                                         [100%]
exit=0
```

16 项通过 = 15 项治理单测 + 1 项身份面集成用例。

**修复前对照**（2026-12-05 首次复现，同一集群、同一库头）：该集成用例报 10 条差异，
全部指向 `outbox_events_y202611` ↔ `outbox_events_y202701` 的分区行与分区索引行，
`generation_spec` 相关差异 0 条——与 PR #84 的改动无关。

---

## 五、PR #84 rebase 后的变更完整性

PR #85 合并后，PR #84 分支 rebase 到最新 `main` 并强制推送，随后复跑 6 项必需检查。

补丁等价性用 `git patch-id --stable` 验证（消除上下文行与父提交差异的干扰）：

| 对象 | patch-id |
| --- | --- |
| `git diff 9f2af38..fe98424`（rebase 前首次提交） | `7926c81925405faa8807cf1bdf5f3a87ace57e9e` |
| `git diff 87a4441..daf1801`（rebase 后） | `7926c81925405faa8807cf1bdf5f3a87ace57e9e` |

两者完全一致；变更规模同为 23 文件 / +1416 / −44。
**结论**：rebase 未引入任何内容变化，治理脚本修复与生成链整改彼此独立。

---

## 六、未改动项（冻结证据）

| 对象 | 证据 |
| --- | --- |
| `data/migrations/identity_surface_baseline.json` | 最近一次修改为 PR #81（`9a94b96`），本轮两次合并均未触及 |
| 迁移历史 | `git diff --stat 9f2af38..HEAD -- data/migrations/` 仅新增 `d2c3b4a5f6e7_generation_spec_content_version.py`（+69），无既有迁移改动 |
| 角色 / RLS / 授权定义 | 未出现在 PR #85 的 2 文件与 PR #84 的 23 文件之外 |
| PR #84 功能提交内容 | 见第五节 patch-id |

合并记录：

| PR | 分支提交 | 合并提交 | 必需检查 |
| --- | --- | --- | --- |
| #85 `fix(governance)` | `4bbe524` | `87a4441` | 6/6 |
| #84 `fix(generation)` | `daf1801` | `8d8180d` | 6/6 |

`main` push CI：`47486983367`（`87a4441`）、`47487252289`（`8d8180d`），均为 success。

---

## 七、待裁决事项：月份连续性检查

**当前不实施**，也不登记为遗留缺陷。理由是「月份连续」尚不是可判定的治理不变量：

- 维护任务可能滞后（`workers/outbox_maintenance/__main__.py` 的 `--ahead` 默认 3，
  但调度失败时不会自动补齐）；
- 历史分区按保留策略摘除或改名归档（`outbox_events_archived_yYYYYMM`）；
- 新分区可能提前创建；
- 不同环境的维护窗口不同。

在没有明确维护策略的前提下强制连续性，会把合法的维护状态判为异常，属于误报换形态。

边界校验已覆盖一个更基础且无歧义的问题：**名称声明的月份必须与数据库实际分区边界一致**。

恢复此项裁决的前置条件（缺一不可）：

1. 分区创建提前量（`--ahead`）在各环境的统一取值；
2. 历史分区保留期限（`--retain-months`）与摘除命名规则；
3. 允许的维护滞后窗口（调度失败后可容忍的最大未建月数）；
4. 缺失分区的容忍条件（是否允许 default 分区承接）；
5. 上述策略在不同环境（开发/预发/生产）是否允许差异。

未满足前，若强行加连续性门禁，等价于把运维调度状态编码进身份面判据。

---

## 八、本轮结论的边界

**已证明**：

- 治理脚本修复消除了跨月误报，且未削弱对真实结构漂移的检测（15 项用例覆盖六类场景）；
- 修复只作用于比较视图，冻结基线与迁移历史未被修改；
- PR #84 的 rebase 是内容等价的（patch-id 一致）；
- 两个 PR 的必需检查与 `main` push CI 全绿。

**未证明**（不得由本轮结果外推）：

| 事项 | 状态 |
| --- | --- |
| V2.0.5 Phase 1 真实生产闭环（剧本导入 → 拆镜 → ShotSpec → ConstraintPack → 生成 → QC → Gate → DeliveryManifest） | 未通过。`DeliveryManifest` 三个动作仍为 `not_implemented`；剧本正文在契约面无落点；ShotVisualPlan 无运行时实现 |
| 真实 `USER_OWN_KEY` 模型调用 | 无证据 |
| 真实视频生成路线 | 未证实（`adapters/video_models/` 仅有 README） |
| ADR-R48 目标环境 E3 备份恢复 / E2 故障注入 / E1 多实例并发 / E4 性能 | `UNPROVEN` |
| QC 语义级画质检测 | 默认仍为 `AssetIntegrityInspector`（资产完整性） |

CI 绿灯只说明自动化检查通过，不替代上述任何一项。

---

## 九、复跑清单

```bash
# 1. 治理脚本单测（无需数据库）
python -m pytest tests/unit/test_dump_identity_surface.py -q

# 2. 身份面集成用例（需真实 PG、已 bootstrap_identity --roles、迁移至 head）
python -m pytest tests/integration/test_identity_surface_pg.py -q

# 3. 生成链相关集成（PR #84 范围）
python -m pytest tests/integration/test_generation_spec_resolver_pg.py \
                 tests/integration/test_generation_worker_concurrency_pg.py \
                 tests/integration/test_asset_registration_saga_e2e.py -q

# 4. 迁移无漂移
python -m alembic check
```

环境要点：新库必须先 `python scripts/bootstrap_identity.py --roles`，否则 API 相关用例全部 401；
`lc_messages='C'`，否则 RLS 断言会因中文错误文案而假失败。
