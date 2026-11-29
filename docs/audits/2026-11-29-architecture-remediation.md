# 2026-11-29 全仓架构审查 · 最优决策落地记录

基线：`main @ 3a7d67d` + 本地 `test/r47-spec-isolation @ 3ac61f3`（R47 隔离测试未推送）。
实施分支：`refactor/arch-audit-2026-11-29`（未提交、未推送）。

## 结论

本轮把审查报告中的 **F1–F6、F8、F10** 落到代码与闸门；**F3/F9** 采用可逆标注/索引，不伪造签署；**F7** 只完成测试分层标记，未改变 CI 全量口径。三条静态闸门（architecture / contract / freeze）与新增两条闸门均 PASS；受影响领域单测 142 项 PASS。

不声称已完成的部分：全量 `pytest`、真实 PG 迁移往返、目标环境压测/故障注入未在本机复跑；Gate 的 `allowed_principals` 仍是描述性文本，没有真实角色名能命中，这是契约层未决项（见下）。

## 逐项落地

| 发现 | 决策 | 落地 |
| --- | --- | --- |
| F1 平台例外过宽 | 收窄到真实共享面，最后删除 `project_planning` 例外 | `PLATFORM_SERVICE_DEPENDENCIES` 只剩 `identity_access`；生产域对 `shot_specs` 的读取改为显式列清单只读 SQL，不再 import `ShotSpecModel`；`SqlAlchemyOutboxWriter` 全部改从 `packages.shared.outbox_writer` 导入 |
| F2 状态机/枚举归属 | 方案 A：状态机跟对象走 | 新建 `production_planning/domain/{enums,state_machine}.py`、`budget_quota/domain/state_machine.py`、`qc_governance/domain/enums.py`；`ShotBudgetRequestStatus` 并入预算域 enums；`NoLifecycleStatus` 下沉 `packages.shared.enums`；`project_planning` 只留自有对象；`contract_check._STATE_MACHINE_SOURCES` 同步 |
| F4 CI/本地口径 | 人类入口与 CI 共用派生目标 | `Makefile` 改 `mypy $(python scripts/mypy_targets.py)`；README 同步；新增测试守 Makefile/README 不再写死四目录；README 密钥扫描状态改为已接入 `secret_scan.py` |
| F5 连接池容量 | 显式 6 池预算，参数配置化 | `Settings.db_pool_size/db_max_overflow`；`_make_engine` 统一读配置；新增 `scripts/check_db_pool_budget.py`（6 池 × 单池 × 副本）；compose PG `max_connections=300`、API 池参数可注入；性能方案 `N×30` → `N×6×(pool+overflow)`，阶段 B 给出 3 副本 5/10 的可行档 |
| F6 负向测试不可追溯 | 机器可读台账 + 闸门 | 新增 `contracts/action_registry/negative_test_binding.yaml`；`scripts/check_negative_test_binding.py` 校验 ACTIVE CRITICAL/HIGH 的绑定或显式缺口，并验证 `path::func` 真实存在；接入 CI 与 `merge_readiness --full` |
| F8 Gate 角色分离 | 明确语义并补负向用例 | 文档化：Gate 的分离 = 授权角色分离 + `decided_by` 服务端派生；Gate 无申请人，故不做主体自批比对。新增 `tests/unit/test_gate_role_separation.py`（纯授权，ACT-GATE-NEG-001）与 API 层 403 用例 |
| F3 空壳目录 | 可逆标注，不直接删除 | 18 个空壳目录加 `README.md` 标注 `ROADMAP · 未实现`；新增 `docs/architecture/empty-directory-register.md` 现状表；`repository-structure.md` 不再把占位写成已归属 |
| F9 ADR-R46 拆分 | 不伪造签署 | 新增 `docs/adr/ADR-R46-split-index.md`，给出 A/B 范围映射与迁移规则；原 ADR 仍是唯一有效文本，待 Owner 签署新件 |
| F10 角色 onboarding | 静态闸门 | 新增 `scripts/check_role_onboarding.py`：角色名唯一、登录角色口令字段在 `Settings`、无迁移引用必须显式标「占位」、registry 域角色必须在 `role_specs` 声明 |
| F7 测试分层 | 路径自动打标 | `pyproject.toml` 增加 `unit`/`integration` marker；`tests/conftest.py` collection hook 按 `tests/integration` 路径自动标记，不改 200 个文件 |

## 验证结果

已跑：

```text
uv run python scripts/architecture_check.py
  PASS：R2 跨服务 0 违规（平台能力 1 项）

uv run python scripts/contract_check.py
  PASS：状态枚举 16 个已实现对象一致；契约一致性通过

uv run python scripts/freeze_manifest.py --check
  PASS：基线 V205-R15 未变，十一类产物哈希一致

uv run python scripts/merge_readiness.py
  PASS：重复键 0 / 同名顶层定义 0 / 覆盖面防呆 OK

uv run python scripts/check_db_pool_budget.py --replicas 1
  PASS：180/300，余量 90

uv run python scripts/check_negative_test_binding.py
  PASS：21 个 ACTIVE CRITICAL/HIGH，4 已绑定 / 17 显式缺口

uv run python scripts/check_role_onboarding.py
  PASS：20 个角色声明一致

uv run mypy packages/shared services/production_planning services/budget_quota services/qc_governance
  Success: no issues found in 101 source files

uv run pytest（受影响领域 + 新增闸门测试）
  142 passed
```

未跑/未证明：

- 全量 `pytest`（本机无 PostgreSQL/Redis，API 用例会 401）；
- 真实 PG 迁移 `upgrade/dowgrade` 往返、目标环境压测；
- GitHub CI（本地无凭据，未推送）；
- Gate 真实授权角色：`PRODUCTION.GATE.APPROVE` 的 `allowed_principals` 是描述句「对应 Gate 授权人类职责主体」，按 `parse_principal_seats` 会被当成一个角色名；当前没有任何真实角色能命中。这是**契约未决项**，不是本轮代码能擅自改的字段。

## 未决项（需 Owner 裁决）

1. **Gate 授权角色名**：把 `allowed_principals` 改成可执行角色集合（如 `导演/制片/内部 QC`）需要契约修订与冻结哈希更新；未改。
2. **17 个 CRITICAL/HIGH 负向缺口**：台账已显式登记，`--strict` 会 FAIL；补齐测试后逐项移除。
3. **空壳目录删 vs 留**：R16 裁决与 TC-6/骨架清单冲突；当前保留并标注，删除需 Owner 明确。
4. **ADR-R46 拆分签署**：当前只有索引，新件需 Owner 签署后才生效。
5. **F7 本地默认快跑**：marker 已就位，但未把 DB 依赖用例从 `unit` 路径迁出；本地无 PG 时仍会失败，CI 全量口径未变。

## 变更边界

- 未提交、未推送、未合并；工作树为新分支上的未提交变更。
- 未修改生产集群、未执行真实数据操作、未改已签署 ADR 正文。
- 迁移文件只改了 import 路径（不改变 DDL），历史 revision 内容未动。
