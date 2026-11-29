# ADR-R48：R1–R8 剩余项的 Owner 裁决与实现边界

- 状态：**SIGNED**（项目所有者 2026-11-29 会话指令「全部按最优的决策补齐，修改，签署」；由实现方按指令转录并记录签署依据，非手写签名）
- 日期：2026-11-29
- 触发：R1–R8 全仓审查的整改状态文档列出 6 项「需 Owner 裁决」与 2 项「无法在本机证明」的边界；本轮要求把剩余项一次性按最优方案裁定、落地并签署，而不是继续留在待裁决
- 关联：`docs/audits/2026-11-29-r1-r8-full-architecture-review.md`、`docs/audits/2026-11-29-r1-r8-remediation-status.md`、ADR-R42、ADR-R46、ADR-R47；基线 `refactor/arch-audit-2026-11-29@73e3b54`

---

## 1. 裁定总表

| 编号 | 议题 | 裁定 | 本轮状态 |
|---|---|---|---|
| D1 | Gate 语义与生命周期 | Gate 是**不可变决策上的只读投影**，不新建可变 `GateInstance` 表；发布准入按 profile 计算，交付入口必须调用 fail-closed 判定 | **已落地**（投影服务 + `GET /gate-decisions/readiness`）；交付入口尚未实现，见 D1.3 |
| D2 | 预算是否硬门禁 | 生成 HTTP 受理必须验证 `shot-budget:<request_id>`：申请 APPROVED、项目/镜头一致、存在 RESERVE 流水；任一不成立拒绝受理 | **已落地**（组合根端口 + 生成路由前置校验） |
| D3 | 模型网关与调用账本 | 传输层 `adapters/model_gateway` 是当前唯一权威；`services/model_gateway` 保持 `ROADMAP`。**不建空账本**：没有真实 provider 调用路径前，`ModelInvocation` 表只会制造「有账本=已治理」的假信号 | **裁决为暂不实现**（触发条件见 D3.3） |
| D4 | QC 语义质量检测 | 语义检测在基准集、真值与互评协议建立前**不得启用**；当前只允许完整性/确定性检测器参与门禁。报告不得声称做过语义验收 | **裁决为暂不实现**（触发条件见 D4.3） |
| D5 | 空壳目录删/合/留 | **全部保留**并标 `ROADMAP · 未实现`，由 Owner 在本 ADR 一次性裁决；Phase 2 立项时逐目录复核，不得因「空」而删除未来契约占位 | **已裁决**（登记见 `docs/architecture/empty-directory-register.md`） |
| D6 | 组合根门面例外 | 只允许 `apps/api/wiring.py` 作为跨域端口组合根；workers 是进程组合根，但**跨服务 repository 直连是债务**，只减不增，按表登记 | **已裁决**（棘轮口径见 D6.3） |
| D7 | SCA 是否阻断 | HIGH/CRITICAL 阻断；同步产出 CycloneDX SBOM 并归档。不再保留 `continue-on-error` | **已落地**（`.github/workflows/ci.yml` security-scan） |
| D8 | 目标环境运行证据 | 本机证据不等于目标环境验收；多实例、故障注入、备份恢复、性能 B/C 未执行前，一律记 `UNPROVEN`，不得写「已验收」 | **裁决为 UNPROVEN**（验收矩阵见 D8.3） |
| D9 | 8 个负向测试缺口 | 对应能力（CANON/RIGHTS/SHOWCASE/REVERSE/DELIVERY）未实现前，缺口保持显式；**不得**用未真实断言的测试凑绑定数 | **维持显式缺口**（台账 13/21） |

---

## 2. D1：Gate 生命周期是投影，不是第二张表

### 2.1 为什么不是 `GateInstance` 表

`GateDecision` 已经是不可变证据：一次审批一条，撤销只能追加新决策。若再建一张
可变的 `gate_instances`，就必须回答「实例状态与最新决策不一致时谁对」。这不是
实现细节，而是第二份事实源：两边都能写，迟早漂移。R5-01 指出的「没有生命周期」
不等于「必须新增可变聚合」——生命周期可以由**最新决策 + 历史条数**完整表达。

因此：

- 当前状态 = 同一 `(project_id, gate_key)` 下 `decided_at` 最新的决策；
- 无决策 = `PENDING`（默认拒绝，不是默认通过）；
- `history_count` 保留重裁决次数，但旧 APPROVED 不会覆盖新 REJECTED；
- 排序确定：`decided_at` → `created_at` → `entity_id`，避免同一秒内两条审批让不同副本看到不同「最新」。

实现落点：

- `services/qc_governance/domain/gate_lifecycle.py`：`project_gate()` 纯投影；
- `services/qc_governance/service/gate_readiness.py`：按 `contracts/gates/release_gates.yaml` 的 profile 计算 `ready/blocking_gate_keys`；`assert_release_ready()` 一次列出**全部**未满足项；
- `services/qc_governance/api/gate_routes.py`：只读端点 `GET /gate-decisions/readiness`，与审批共用 Gate 治理角色凭据。

### 2.2 发布阻断的边界

本 ADR 只证明「准入判定可调用、可测试」，**不声称发布已被拦截**。交付 Manifest
能力（`DELIVERY.MANIFEST.APPROVE` / `RELEASE`）仍未实现；在其实现时，发布入口
必须先调用 `GateReadinessService.assert_release_ready()`，且不得提供绕过参数。
在那之前，任何文档/响应不得写「Gate 已阻断发布」。

### 2.3 发布 profile

`contracts/gates/release_gates.yaml` 是唯一目录：`DELIVERY` 要求 Gate4、PictureLock、
权利证据、终检报告；`INTERNAL_SCREENING` 只要求 Gate4 与终检报告。新增/改名
必须先改该文件并走 ADR 修订；删除 required 项等于放宽准入，必须留痕。

---

## 3. D2：预算引用必须是可验证的预留，不是自由字符串

### 3.1 判定链

生成受理时按顺序验证，任一失败即拒绝：

1. `budget_ref` 形如 `shot-budget:<request_id>`；裸 id、其它前缀、空串全拒绝；
2. 申请存在且可见（RLS 租户上下文由统一依赖注入）；
3. 申请状态 = `APPROVED`；
4. 申请 `project_id/shot_id` 与生成请求一致；
5. 存在指向该申请的 `RESERVE` 流水。

通过后返回 RESERVE 流水实体 id（当前路由只用于判定，不写入任务）。

### 3.2 为什么不在这里再 RESERVE 一次

审批动作 `BUDGET.SHOT.APPROVE` 已在同一事务里追加 RESERVE，额度在审批时就被占住。
生成受理再 RESERVE 会重复占额；生成时改为「验证已有 RESERVE」才是正确的硬门禁。
释放/冲销仍走 `BUDGET.SHOT.RELEASE` / `REFUND`；生成失败后的补偿**当前不是自动**
的，由运维按账本执行，这一点在 D2.3 明示，不假装已闭环。

### 3.3 补偿边界（明确未做）

- 生成任务失败后**不会自动释放**预留；需要 `BUDGET.SHOT.RELEASE` 显式操作；
- 生成成功后的 `SETTLE` 账本尚未接入 worker；当前账本只有 RESERVE/RELEASE/REFUND 语义；
- 在这两项完成前，预算只能宣称「受理硬门禁」，不能宣称「全生命周期自动结算」。

实现落点：

- `packages/shared/budget_ports.py`：生产域只依赖端口协议；
- `services/budget_quota/repository/generation_budget_guard.py`：数据属主侧实现 + 纯判定函数；
- `apps/api/wiring.py`：只登记 factory，不把预算域实现泄漏进生产路由；
- `services/production_planning/api/generation_routes.py`：受理前调用，装配缺失 fail-closed；请求模型 `budget_ref` 加 `^shot-budget:[^:]{1,64}$`。

---

## 4. D3：模型网关保持传输层，不建空账本

### 4.1 现状硬事实

- `adapters/model_gateway/` 有真实 OpenAI-compatible 传输实现与配置校验；
- `services/model_gateway/` 只有 `.gitkeep`/README，标 `ROADMAP · 未实现`；
- 全仓没有 `ModelInvocation` 实体、表、账本写入点；
- `generation_tasks.model_adapter_ref` 仍是 ≤128 字符引用，没有 provider 能力注册表。

### 4.2 为什么不在本轮建表

在没有真实 provider 调用路径、失败重试语义、成本口径与能力矩阵之前建
`ModelInvocation`，只能得到一个「有表但没人写/写了不可信」的账本。那会让下一轮
审查看到「调用账本已存在」而误判治理完成——这正是 R5-03 要避免的假信号。

### 4.3 触发条件（满足后另立 ADR + 迁移）

同时满足才启动：

1. 真实 provider 接入（至少一个非测试网关），且调用在 CI 外可复现；
2. provider 能力矩阵（模型/分辨率/时长/并发/计费单位）成为契约文件；
3. 执行器能在**同一任务尝试**内拿到幂等键，失败重试不重复记账；
4. 成本结算口径与预算 `SETTLE` 能对齐。

在此之前，`model_adapter_ref` 只是执行器选择依据，不是治理账本。

---

## 5. D4：QC 语义检测在基准建立前不启用

### 5.1 现状

`workers/qc/detectors.py` 注册的是 `project_scope` / `sha256_format` /
`content_verifiable` 等确定性检测；没有语义模型、没有基准集、没有真值标签、
没有互评协议。报告按 name/version 记账，这是正确的可追溯形态，但不能被解读为
「语义质量已检测」。

### 5.2 裁定

- 语义检测不得作为门禁 PASS 的必要条件，也不得给出「语义合格」结论；
- 任何对外报告只能描述已执行的确定性检测项；
- 新增语义检测器必须先有基准集、阈值、误判率与人工复核协议，另立 ADR。

### 5.3 触发条件

基准集 ≥ 200 条带真值样本、双人标注一致性 ≥ 0.8、误判/漏判可统计、失败可回滚，
四项齐备后才允许进入灰度；灰度期只观察不阻断。

---

## 6. D5：空壳目录保留

Owner 裁决：**全部保留**，不删除、不合并。理由：

- 它们是数据所有权/契约占位，删除会让后续立项重新发明目录与边界；
- 当前已统一标 `ROADMAP · 未实现`，不会伪装成可用能力；
- Phase 2 立项时逐目录复核，届时若确认不再需要，再走「删除 + 契约修订」。

登记以 `docs/architecture/empty-directory-register.md` 为准；本轮只把状态从
「待 Owner 裁决」改为「Owner 已裁决：保留」。

---

## 7. D6：组合根例外与 worker 债务棘轮

### 7.1 允许

`apps/api/wiring.py` 可以作为跨域端口组合根，import 各数据属主提供的 lookup/guard
factory；这是「装配」而不是「业务直连」，且只允许此一处。

### 7.2 不允许新增

- 生产服务不得 import 另一服务的 repository/ORM/domain；
- API 路由不得 import 预算域仓储（本轮预算准入已改为端口 + 组合根）；
- workers 跨服务 repository 直连**只减不增**。

### 7.3 棘轮口径

当前外层越界 import 36 处（`D:\tmp\boundary.out`，2026-11-29）。本轮不一次性重写
worker 组合，因为那会把「可回归的生产链」拆成大面积改动；改为登记基线并冻结：

- 新增任何 `workers/* -> services/*/repository` 或跨服务 domain/service import，
  在评审中按回归处理；
- 每次触碰对应 worker 时，优先把直连收敛为该服务的公开 facade；
- 36 这个数字是**债务上限**，不是目标。

---

## 8. D7：SCA 阻断与 SBOM

`security-scan` 从 report-only 改为阻断：

- `uv export` 从锁文件导出运行时依赖；
- `pip-audit` 发现已知漏洞即 job 失败；
- `cyclonedx-py requirements` 产出 `sbom.json`，`upload-artifact` 归档；
- 不再使用 `continue-on-error`。

边界：pip-audit 只覆盖 Python 依赖，不覆盖基础镜像 OS 包；镜像层扫描（Trivy）
仍未接入，不得宣称「供应链全量扫描」。

---

## 9. D8：目标环境证据保持 UNPROVEN

本机已执行：迁移往返、全量 pytest、空集群 fail-closed、镜像冒烟、契约/负向/角色
onboarding、SCA。**目标环境未执行**：多实例并发、故障注入、备份恢复、性能 B/C。

裁定：在上述四项完成前，`production-readiness-checklist.md` 的相关条目只能记
`UNPROVEN`；验收证据必须来自目标环境原始日志与可复跑命令，不能由本机结果替代。
验收矩阵与证据模板见 `docs/runbooks/target-environment-acceptance.md`（本轮补齐）。

---

## 10. D9：8 个负向缺口保持显式

`check_negative_test_binding.py` 当前 21 个 ACTIVE CRITICAL/HIGH，13 已绑定、
8 显式缺口。缺口对应能力未实现：

CANON.CHANGE.APPROVE、RIGHTS.STATUS.CHANGE、SHOWCASE.SNAPSHOT.REVOKE、
SHOWCASE.SHARE.REVOKE、REVERSE.ANALYSIS.CONFIRM、DELIVERY.SPEC.APPROVE、
DELIVERY.MANIFEST.APPROVE、DELIVERY.MANIFEST.RELEASE。

裁定：缺口保持显式，不得用「测试拒绝了一个不存在的端点」凑绑定；能力实现时
必须同时补真实断言拒绝的负向用例，再改台账。

---

## 11. 签署与生效

- 签署依据：项目所有者 2026-11-29 会话指令「全部按最优的决策补齐，修改，签署」；
- 生效范围：D1/D2/D5/D6/D7 的裁定立即约束后续实现；D3/D4/D8/D9 是**暂不实现/
  UNPROVEN/显式缺口**的裁定，不产生「已完成」声明；
- 变更控制：D1 的 gate 目录、D2 的 `budget_ref` 格式、D7 的阻断策略若需修改，
  必须另立 ADR 或修订本 ADR，不得在代码里静默放宽；
- 指纹：见 `docs/adr/ADR-R48-VERSION.txt`（正文不内嵌自身哈希）。

---

## 12. 本轮实际改动清单（签署时核对）

| 文件 | 作用 |
|---|---|
| `contracts/gates/release_gates.yaml` | 发布 profile 唯一目录 |
| `services/qc_governance/domain/gate_lifecycle.py` | Gate 只读投影 |
| `services/qc_governance/service/gate_readiness.py` | 发布准入判定 + fail-closed 断言 |
| `services/qc_governance/api/gate_routes.py` | `GET /gate-decisions/readiness` |
| `services/qc_governance/repository/sqlalchemy_repo.py` | 决策历史确定性排序 |
| `packages/shared/budget_ports.py` | 预算准入端口协议 |
| `services/budget_quota/repository/generation_budget_guard.py` | 数据属主实现 + 纯判定 |
| `services/budget_quota/repository/sqlalchemy_repos.py` | 按 request_id / approval_ref 查询 |
| `services/production_planning/api/generation_routes.py` | `budget_ref` 格式 + 受理前校验 |
| `apps/api/wiring.py` | 预算 guard factory 装配 |
| `.github/workflows/ci.yml` | SCA 阻断 + SBOM |
| `contracts/runtime/action_implementations.yaml` | readiness 端点登记为审批动作的 extra_route |
| `tests/unit/test_gate_readiness.py` | Gate 投影/准入 6 例 |
| `tests/unit/test_generation_budget_gate.py` | 预算格式/资格/装配 7 例 |
| `docs/runbooks/target-environment-acceptance.md` | 目标环境验收矩阵与证据模板 |
| `docs/architecture/empty-directory-register.md` | 空壳目录 Owner 裁决留痕 |
| `docs/audits/2026-11-29-r1-r8-remediation-status.md` | 状态更新 |
