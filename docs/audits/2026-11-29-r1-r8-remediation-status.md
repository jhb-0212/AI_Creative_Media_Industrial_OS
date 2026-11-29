# 2026-11-29 R1–R8 整改落地状态

基线：`refactor/arch-audit-2026-11-29 @ 73e3b54`
工作树：`D:\tmp\arch-push-20261129`
代码整改最终 HEAD：`7005d7b`（Gate 准入投影/预算硬门禁/SCA 阻断 + ADR-R48 签署链的最后一个代码提交）
整改提交链：`d1ecc04`（主体）→ `35accdd`（CI 步骤归属与基线 lint）→ `c960098`（平台白名单用例与闸门登记）→ `06629b8`（状态文档）→ `760b4dd`（R48 实现 + 签署）→ `9764e6c`（Callable 导入来源）→ `7005d7b`（生成请求契约夹具改用可验证预算引用）
远端：`refactor/arch-audit-2026-11-29`（分支 HEAD 随文档回写推进，以分支链接为准）
CI（代码 HEAD）：`https://github.com/jhb-0212/AI_Creative_Media_Industrial_OS/actions/runs/46269480067`，**6/6 job success**
（lint-and-test、contract-check、fresh-cluster-bootstrap、image-build、permission-negative-tests、security-scan）
CI（本文档回写）：`https://github.com/jhb-0212/AI_Creative_Media_Industrial_OS/actions/runs/46270010691`，**6/6 job success**

本文件对应审查报告 `docs/audits/2026-11-29-r1-r8-full-architecture-review.md` 的 24 项裁决。
只记录**已在代码/契约/文档中落地并能本地复算**的部分；未执行目标环境验证的部分单列为
UNPROVEN，不把“代码写了”当成“生产已证明”。

## 1. 已落地

| 编号 | 原结论 | 落地内容 | 本地证据 |
| --- | --- | --- | --- |
| R3-04 | REFACTOR：Gate 授权字段混描述与角色，CRITICAL Gate 永久 403 | `ActionDefinition` 新增 `allowed_role_keys`；新增 `contracts/action_registry/principal_roles.yaml`；`PRODUCTION.GATE.APPROVE` 拆为 `allowed_principals`（人类可读说明）+ `allowed_roles`（导演/制片/内部 QC/权利职责）+ `approval_note`；`parse_principal_seats` 优先吃 `allowed_roles`；OpenAPI `x-afs-allowed-roles` 同步；`contract_check` 新增角色键校验；Gate 正向用例补“导演/内部 QC 可通过” | `contract_check` PASS：108 action / 1 action 使用 `allowed_roles`；`test_gate_role_separation.py` 正向 2 例 + 负向 1 例 PASS |
| R3-02 | IMPROVE：`save_versioned_entity` 冲突时不留内存回滚 | 推进前 `before = dict(vars(entity))`；`mutation` / `repository.save` 失败或 `ConcurrentModificationError` 时恢复内存字段 | `test_optimistic_lock.py` 4 例 PASS，含新增冲突回滚用例 |
| R4-02 | REPLACE：`temporalio` 核心依赖 0 使用 | `temporalio>=1.6` 从核心依赖移入 `[project.optional-dependencies].temporal`；`uv.lock` 重生成（91 packages） | `uv export` 成功；`pip-audit` 无已知漏洞 |
| R1-03 | IMPROVE：文档把未来能力写成现状 | README 17→24 不变量、身份签发端点说明；`repository-structure.md` 的 Inbox/Orchestrator/ModelGateway/Temporal/RabbitMQ/Outbox 归属改为实际状态；生产准入清单 CI 数量与 B2 证据边界修正 | 文档逐处核对；`freeze_manifest --check` PASS |
| R1-02 | IMPROVE：服务门面缺失，外层直连内部 | 新增 `services/project_planning/composition.py` 作为该服务唯一装配入口；`project_routes` / `episode_routes` / `script_routes` / `shot_planning_routes` 全部改为只 import 组合函数，不再直接 import repository | `ruff` / `mypy` PASS；项目/镜头/剧本相关单测通过（无 DB 用例除外） |
| R1-05 | IMPROVE：跨域 ShotSpec 列级投影缺签名测试 | `SHOT_SPEC_SELECT_COLUMNS` 成为查询列唯一源码常量；新增 `test_shot_spec_projection_signature.py`，把查询列与 `DOMAIN_GRANTS[PRODUCTION_PLANNING]` 的 SELECT 授权列逐列比对 | 2 例 PASS；`architecture_check` R2 0 违规 |
| R6-02 | IMPROVE：Worker 无可观测性 | `workers/relay` 与 `workers/qc` 在常驻模式用 `prometheus_client.start_http_server` 暴露 `/metrics`（端口 `9101` / `9102`，仅绑定 `127.0.0.1`）；配置项可覆盖 | `ruff` / `mypy` PASS；非常驻 `--once/--sweep` 不启动端口，避免测试/CI 端口冲突 |
| R6-03 | IMPROVE：负向测试 17 缺口且无正向矩阵 | Gate 补正向（合法角色可通过）；把**已有且真实断言拒绝**的 9 个用例绑定到台账：SHOT.REVISION.CONFIRM、SHOTSPEC.LOCK、CONSTRAINT.PACK.LOCK、CONSTRAINT.PACK.STATUS.CHANGE、ASSET.VERSION.APPROVE、ASSET.STATUS.CHANGE、SHOT.DRAFT.CONFIRM、QC.TASK.RECOVER、OUTBOX.DEAD_LETTER.REPLAY | `check_negative_test_binding.py` PASS：21 个 ACTIVE CRITICAL/HIGH，**13 已绑定 / 8 显式缺口**（余下 8 个动作所属能力尚未实现） |
| R6-05 | IMPROVE：无 SCA | CI 新增 `security-scan` job（`uv export` + `pip-audit`，当前 `continue-on-error`）；本地与 CI 均执行 `pip-audit` | 本地 `pip-audit`：`No known vulnerabilities found`；CI `security-scan` job success（run 46263300649） |
| R3-03 | UNPROVEN：有签发进程，无 token 端点 | `workers/identity` 新增 `POST /internal/token`：**默认关闭**（未配置 `IDENTITY_TOKEN_ISSUANCE_SECRET` 时 503），配置后必须携带 `X-Identity-Issuance-Secret`；不接受调用方指定 issuer/audience/ttl；令牌不落日志 | 新增 3 例：未配置 503、错密钥 401、正确密钥签出的令牌可被公钥验签且 claims 完整；`test_identity_process.py` 7 例 PASS |
| R5-04 | IMPROVE：QC 只有文件完整性，无语义质量检测 | 新增 `workers/qc/detectors.py` 检测器注册表：检测项名称/版本/实现分离，报告按 name 记版本，重复名装配期拒绝，单检测器异常转成 `passed=False`；默认注册 project_scope / sha256_format / content_verifiable | `test_qc_worker.py` 12 例 PASS，含“检测器异常不得让报告静默少一项”“重名拒绝”两例；语义质量检测仍缺席（见 §2） |
| R5-01 | IMPROVE：Gate 只有决策记录 | **Owner 裁决（ADR-R48 §2）**：Gate 生命周期是「不可变决策上的只读投影」，不建可变 `GateInstance` 表。新增 `domain/gate_lifecycle.py`、`service/gate_readiness.py`、`contracts/gates/release_gates.yaml` 与 `GET /gate-decisions/readiness`；profile 必需 gate 任一缺失/被拒即 `BLOCKED`，`assert_release_ready()` 一次列出全部阻塞项 | 新增 `test_gate_readiness.py` 6 例 PASS（PENDING/最新决策/缺失/被拒/全通过/未知 profile/全阻塞项）；契约闸门 PASS |
| R5-02 | IMPROVE：`budget_ref` 可伪造 | **Owner 裁决（ADR-R48 §3）**：生成 HTTP 受理必须验证 `shot-budget:<request_id>`：申请 APPROVED、项目/镜头一致、存在 RESERVE 流水；端口声明在 `packages/shared/budget_ports.py`，实现与查询在预算域，装配只在 `apps/api/wiring.py`；请求模型加格式约束；装配缺失 fail-closed | 新增 `test_generation_budget_gate.py` 7 例 PASS（格式/未批准/跨项目/无 RESERVE/合格/模型校验/装配键一致）；`architecture_check` R1/R2 0 违规 |
| R6-05 | IMPROVE：SCA report-only | **Owner 裁决（ADR-R48 §8）**：`security-scan` 去掉 `continue-on-error`，pip-audit 阻断；新增 CycloneDX SBOM 生成并 `upload-artifact` 归档 | 本地 `pip-audit` 无已知漏洞；CI run 46269480067 中 pip-audit、SBOM 生成、SBOM 上传三步均 success |
| R1-04 | UNPROVEN：空壳目录删/留未裁决 | **Owner 裁决（ADR-R48 §6）**：全部保留，不删除、不合并；`empty-directory-register.md` 写入裁决依据与 Phase 2 复核出口 | 文档可核对 |

## 2. 未证明 / 仍缺

以下不是“做了一半所以算通过”，而是当前分支**没有**证据：

- **R5-01 Gate 生命周期**：Gate 投影与发布准入判定已落地（见 §1）；但**真实交付入口尚未实现**，因此不能声称「发布已被 Gate 拦截」。`services/orchestrator` 仍为空壳；它不应拥有 `GateInstance`，见 ADR-R48 §2。
- **R5-02 预算硬门禁**：HTTP 生成受理已强制验证 `shot-budget:<request_id>` + APPROVED + 同项目/镜头 + RESERVE（见 §1）；但**生成失败后的自动 RELEASE 与成功后的 SETTLE 尚未接入 worker**，预算生命周期不是端到端闭环。E2E/脚本直接调 `GenerationService` 不经过 HTTP guard，不能算「预算已全链路硬门禁」。
- **R5-03 模型网关/调用账本**：**Owner 裁决为暂不实现（ADR-R48 §4）**。`services/model_gateway` 仍为空壳；`model_adapter_ref` 仍是自由字符串；无 `ModelInvocation` 表与 provider 能力校验。不建空账本，触发条件四条全部满足后另立 ADR。
- **R5-04 语义质量检测**：**Owner 裁决为不启用（ADR-R48 §5）**。注册表只注册完整性/确定性检测器；语义检测在基准集、真值、互评协议建立前不得进入门禁，报告不得声称“语义已检”。
- **R6-03 剩余 8 个负向缺口**：**Owner 裁决为保持显式（ADR-R48 §10）**。CANON.CHANGE.APPROVE、RIGHTS.STATUS.CHANGE、SHOWCASE.SNAPSHOT.REVOKE、SHOWCASE.SHARE.REVOKE、REVERSE.ANALYSIS.CONFIRM、DELIVERY.SPEC.APPROVE、DELIVERY.MANIFEST.APPROVE、DELIVERY.MANIFEST.RELEASE。对应能力尚未实现，不用“拒绝一个不存在的端点”凑绑定。
- **R6-05 CI SCA**：**Owner 裁决为阻断（ADR-R48 §8）**。pip-audit 已改为阻断并产出 SBOM；但镜像 OS 层未接 Trivy，不能声称“供应链全量扫描”。
- **R2-02 / R6-04 运行证据**：当前分支 CI 已多次跑通；但**目标环境**（staging/生产形态）的多实例、故障注入、备份恢复、性能阶段 B/C 仍未执行。**Owner 裁决为 UNPROVEN（ADR-R48 §9）**，验收矩阵与证据模板见 `docs/runbooks/target-environment-acceptance.md`。
- **R1-02 外层 36 处直连**：**Owner 裁决为债务棘轮（ADR-R48 §7）**。`apps/api/wiring.py` 作为唯一跨域端口组合根；workers 跨服务 repository 直连只减不增，36 是上限不是目标。project_planning 门面已收敛，其他服务门面未完成。
- **R1-05 端口/DTO**：列签名测试已补，但查询列与授权列仍是两份声明，未抽成单一端口/DTO。
- **R3-03 对外登录闭环**：内部签发端点默认关闭且只解决“私钥只在身份进程”；面向终端用户的登录/换 token 仍未定义，是否接外部 IdP 仍**未裁决**（ADR-R48 未覆盖此项，留待身份域立项）。
- **R1-04 空壳目录**：**Owner 已裁决保留（ADR-R48 §6）**，不再挂“待裁决”。

## 3. 本地复算命令与结果

```text
python scripts/architecture_check.py
  PASS：R1 方向 0 / R2 跨服务 0（平台能力 1 项）/ R3 循环 0 / R4 进程边界 0 / R5 内核持久化 0

python scripts/contract_check.py
  PASS：108 action / 1 action 使用 allowed_roles / 24 条安全不变量 / 契约一致性通过

python scripts/freeze_manifest.py --check
  PASS：基线 V205-R15 未变 / 十一类产物哈希一致

python scripts/check_negative_test_binding.py
  PASS：21 个 ACTIVE CRITICAL/HIGH，13 已绑定 / 8 显式缺口

python -m pytest tests/unit/test_identity_process.py
  7 passed

python -m pytest tests/unit/test_qc_worker.py
  12 passed

python -m pytest tests/unit/test_shot_spec_projection_signature.py tests/unit/test_gate_role_separation.py tests/unit/test_optimistic_lock.py
  10 passed

python -m pytest tests/unit/test_gate_readiness.py tests/unit/test_generation_budget_gate.py
  13 passed（Gate 投影/准入 8 + 预算格式/资格/装配 7）

uvx --from pip-audit pip-audit -r requirements.txt
  No known vulnerabilities found（自身包 ai-creative-media-industrial-os 不在 PyPI，跳过）

GitHub Actions run 46263300649（push c960098）
  success：lint-and-test / contract-check / fresh-cluster-bootstrap /
           image-build / permission-negative-tests / security-scan（6/6）
  其中 lint-and-test 在真实 PostgreSQL 上完成：
    ruff → mypy(240 files) → bootstrap roles → alembic upgrade head →
    pytest tests → alembic check → migration downgrade/upgrade 往返

GitHub Actions run 46269480067（push 7005d7b，R48 最终）
  success：6/6（同上六个 job）
  security-scan 逐步：pip-audit (blocking) success / Generate CycloneDX SBOM success /
                     Upload SBOM success（SBOM 已归档，不再是 report-only）
```

## 4. 变更边界

- 已提交并推送到 `refactor/arch-audit-2026-11-29`；**未合并到 main**。
- CI 已跑通，但目标环境（staging/生产形态）的多实例、故障注入、备份恢复、性能 B/C 仍未执行，ADR-R48 §9 裁定为 `UNPROVEN`。
- 未修改生产集群、未执行真实数据操作、未改已签署 ADR-R46 正文。
- 本轮**未新增数据库迁移**：Gate 采用投影、预算准入复用既有账本，模型账本按 ADR-R48 §4 暂不建表。`GateInstance` / `ModelInvocation` 若未来落地，必须另走迁移与 Owner 签署。
- 空壳目录按 ADR-R48 §6 全部保留；`docs/architecture/empty-directory-register.md` 仍为唯一现状表。
- 本轮签署：ADR-R48（SIGNED，依据 2026-11-29 Owner 指令）；指纹见 `docs/adr/ADR-R48-VERSION.txt`。
