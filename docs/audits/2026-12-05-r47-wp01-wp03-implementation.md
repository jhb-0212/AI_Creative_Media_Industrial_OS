# R47 执行链整改：WP-01～WP-03 实施记录

**基线**：`main` @ `9f2af388`（PR #83）
**范围**：Owner 授权的 WP-01（身份完整性）、WP-02（执行参数贯通）、WP-03（生产准入闭合）
**未进入范围**：WP-04 的 P2-5 / P2-6 / P2-7；生产部署、真实凭据轮换、真实模型调用

三个设计裁决按 Owner 口径落地：

| 裁决 | 采用 |
| --- | --- |
| 内容版本 | A：独立字段 `spec_schema_version`，信封 `schema_version` 保持全局 205 |
| 摘要重建 | `GenerationSpec.rehydrate()` 工厂，保留持久化摘要 |
| model_id 来源 | 本轮未动（属 WP-04 P2-7） |

---

## 一、WP-01：GenerationSpec 身份完整性

### 1.1 内容版本与信封版本分离

- 领域新增 `spec_schema_version: int = SPEC_SCHEMA_VERSION`，与信封
  `schema_version`（205）彻底分开。
- 摘要域前缀改为 `afs:generation-spec:v{spec_schema_version}`。v1 展开后与历史常量
  `afs:generation-spec:v1` 逐字节相同，**存量摘要继续有效**；版本升级会换前缀，
  从而换身份。
- 新增 `SUPPORTED_SPEC_SCHEMA_VERSIONS = frozenset({1})`，resolver 用支持集判定，
  不再拿两个不同语义的整数比较。

### 1.2 `rehydrate()`：持久化重建不再覆盖摘要

- `__post_init__` 在 `_rehydrated` 标记下保留数据库原值，只做形态校验
  （摘要必须是 64 位小写十六进制）。
- 新建路径行为不变：仍以内容反推 `generation_spec_id`，内容与 id 不一致照样报错
  （`test_direct_construction_still_rejects_content_id_mismatch` 钉住）。
- 仓储 `_spec_to_domain()` 改走 `rehydrate()`。

### 1.3 双哈希独立校验

`verify_content_hashes()` 分别重算 `spec_sha256`（身份域）与 `prompt_sha256`（正文），
返回不一致列名。resolver 用它替代原先的「重算值与自身比较」：那个比较在摘要被
`__post_init__` 覆盖后恒真，`spec-tampered` 实际是死代码。

### 1.4 迁移 `d2c3b4a5f6e7`

- `generation_specs.spec_schema_version INTEGER NOT NULL DEFAULT 1`
  + `CHECK (spec_schema_version >= 1)`。
- 存量行一次性获得 1：此前只有 v1，这是事实值而非占位默认，避免了「加列—回填—
  改非空」三步之间的 NULL 窗口。
- ORM 同步声明该列与 CHECK，`alembic check` 无漂移。

### 1.5 顺带修复：resolver 缺组织维度

原 `RepositorySpecResolver` 只注入租户上下文。规格策略是「租户谓词 + 父项目
EXISTS」，而父项目行受组织谓词约束——带 `organization_id` 的项目在子查询里不可见，
EXISTS 恒假，症状是「规格存在却 `spec-missing`」，且只在组织租户下出现。

改为 `set_session_scope(tenant_id, organization_id)`（ADR-R24 的双维度注入），组织
取自任务行 `organization_id`。

---

## 二、WP-02：执行参数贯通

- `ResolvedGenerationInput` 增加 `generation_parameters`。
- resolver 返回冻结参数。
- executor 在规格分支把参数放进 `GenerationRequest.extra`；内联分支为空。
  执行期不补任何默认值——缺省由规格表达。
- 网关适配器原有的 `extra` 合并逻辑（且禁止覆盖 `model`/`prompt`/`n`/`response_format`）
  首次真正被填写。

判据：`tests/unit/test_generation_spec.py` 断言 Fake 网关收到的 `extra == {"seed": 7}`；
`tests/unit/test_openai_compatible_gateway.py` 已有「extra 不能覆盖 model、但 seed 必须进 payload」。

---

## 三、WP-03：生产准入闭合

- `Settings.allow_inline_generation`（默认 `False`）+ 属性
  `inline_generation_allowed = allow_inline_generation and app_env != "production"`。
- `GenerationService(..., allow_inline: bool = False)`：构造期策略，默认 fail-closed；
  任何忘记传参的装配都拿不到内联入口。
- 拒绝发生在 `get_route_by_ref` 之后、任何写入之前：任务不落库、事件不登记
  （`test_inline_is_rejected_by_default_before_any_write`）。
- 装配点 `apps/api/wiring.py::register_generation_policy`；读取点
  `generation_routes._INLINE_POLICY_STATE_KEY`，两边字面量由单测钉死。
- 测试路径（E2E / 单测 / 并发集成）显式 `allow_inline=True`——它们本来就是测试入口。

---

## 四、测试证据

真实 PostgreSQL 16.15（临时集群，独立端口 55438，数据目录在 Temp，用后销毁），
先 `scripts/bootstrap_identity.py --roles`、再 `alembic upgrade head`。

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 迁移到 head | `alembic upgrade head` | 成功，head = `d2c3b4a5f6e7` |
| 模型漂移 | `alembic check` | No new upgrade operations detected |
| 回滚往返 | `alembic downgrade -1` → `upgrade head` | 列删除/重建对称 |
| 单元测试 | `pytest tests/unit` | 全通过（1 条既有 skip） |
| 集成测试 | `pytest tests/integration` | 仅 1 条既有失败，见下 |
| 其它套件 | `pytest tests/{architecture,engineering,permission,e2e,resilience}` | 全通过 |
| 静态检查 | `ruff check .` / `mypy apps services packages workers adapters` | 通过（244 文件） |

新增用例：

| 文件 | 覆盖 |
| --- | --- |
| `tests/unit/test_generation_spec_identity_integrity.py`（12） | v1 前缀兼容、版本进身份域、版本不进 payload、rehydrate 保留摘要、摘要缺失/畸形、四类篡改、重建后执行输入不变 |
| `tests/unit/test_generation_inline_admission.py`（9） | 默认拒绝且零写入、显式开启放行、非 `inline:` 形态拒绝、生产硬关、装配键一致 |
| `tests/integration/test_generation_spec_resolver_pg.py`（6） | 真实域角色 + RLS 下解析成功（含组织维度）、跨租户不可见、正文篡改拒绝、版本不支持 fail-closed、存量行默认 v1、重复解析输入一致 |

### 唯一失败项（与本改动无关）

`tests/integration/test_identity_surface_pg.py::test_live_surface_matches_baseline`：
差异全部是 `outbox_events_y2026xx` 月度分区（基线记录 202611/202612，当前运行生成
202612/202701）。分区名由迁移按当前月份计算，基线是某一时刻的快照，因此该用例随
日期漂移必然失败。差异项中不含 `generation_specs`（`grep -c generation_specs` = 0）。

这是既有缺陷，未在本次改动内修复（重写基线属独立治理动作）。

---

## 五、边界与遗留

**改动文件（17 改 + 4 新增）**：领域/仓储/服务/路由/装配/配置/执行器/解析器/迁移/CI
head 常量，以及相应测试。

**未做**：

- WP-04：P2-5 媒体能力注册表、P2-6 downgrade 数据保全、P2-7 `model_id` 与
  `adapter_ref` 拆分。
- 未提交、未推送、未触发 CI；工作区改动保留待审。
- `tests/integration/test_identity_surface_pg.py` 的日期相关基线漂移。

**顺带发现（未修）**：`scripts/verify_r16_persistence.py` 以
`prompt_ref="prompt-v"` 调用 `request_generation`，该形态在本次改动之前就已被
「只允许 `inline:`」的规则拒绝——脚本在 main 上即不可运行。
