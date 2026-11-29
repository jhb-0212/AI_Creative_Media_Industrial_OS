# 2026-11-29 R1–R8 整改落地状态

基线：`refactor/arch-audit-2026-11-29 @ 73e3b54`
工作树：`D:\tmp\arch-push-20261129`
整改提交：`d1ecc04`（主体）→ `35accdd`（CI 步骤归属与基线 lint）→ `c960098`（平台白名单用例与闸门登记）
远端：`refactor/arch-audit-2026-11-29`
CI：`https://github.com/jhb-0212/AI_Creative_Media_Industrial_OS/actions/runs/46263300649`，**6/6 job success**
（lint-and-test、contract-check、fresh-cluster-bootstrap、image-build、permission-negative-tests、security-scan）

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
| R1-04 | UNPROVEN：空壳目录删/留未裁决 | 保留并全部标 `ROADMAP · 未实现`，`empty-directory-register.md` 登记；本轮**未删除**任何空壳目录 | 文档登记可核对；删/留仍待 Owner 裁决 |

## 2. 未证明 / 仍缺

以下不是“做了一半所以算通过”，而是当前分支**没有**证据：

- **R5-01 Gate 生命周期**：`GateDecision` 仍是 `envelope_only / immutable_record`；`GateInstance`、准入条件、产物校验、发布阻断未实现。`services/orchestrator` 仍为空壳。是否把 Gate 做成真门禁，仍需 Owner 裁决。
- **R5-02 预算硬门禁**：`GenerationService.request_generation` 仍接收自由 `budget_ref: str`，未调用 `BudgetService.reserve/settle`；预算仍是事后账本，不是生成准入。`budget_ref` 目前可伪造。
- **R5-03 模型网关/调用账本**：`services/model_gateway` 仍为空壳；`model_adapter_ref` 仍是自由字符串；无 `ModelInvocation` 账本、provider 健康与能力校验。
- **R5-04 语义质量检测**：注册表已就位，但只注册了完整性检测器。分辨率、时长、黑帧、模糊、身份一致性、语义一致性等确定性/模型检测器未实现；报告不得声称“语义已检”。
- **R6-03 剩余 8 个负向缺口**：CANON.CHANGE.APPROVE、RIGHTS.STATUS.CHANGE、SHOWCASE.SNAPSHOT.REVOKE、SHOWCASE.SHARE.REVOKE、REVERSE.ANALYSIS.CONFIRM、DELIVERY.SPEC.APPROVE、DELIVERY.MANIFEST.APPROVE、DELIVERY.MANIFEST.RELEASE。对应能力尚未实现，补测没有可执行入口。
- **R6-05 CI SCA**：`security-scan` job 未在 GitHub 执行；未加 Trivy / SBOM；critical 是否阻断未裁决。
- **R2-02 / R6-04 运行证据**：当前分支 CI 已跑通（run 46263300649，6/6 job success），包含真实 PostgreSQL 的迁移、`alembic check`、迁移 downgrade/upgrade 往返、`pytest tests`、fresh-cluster fail-closed 与镜像冒烟；但**目标环境**（staging/生产形态）的多实例、故障注入、备份恢复、性能阶段 B/C 仍未执行。
- **R1-02 外层 36 处直连**：`apps/api/wiring.py` 的 2 处属组合根例外，未闸门化；`workers/generation`、`workers/qc`、`workers/relay` 仍有 34 处直接 import 服务内部 repository/domain/service。project_planning 门面已收敛，其他服务门面未完成。
- **R1-05 端口/DTO**：列签名测试已补，但查询列与授权列仍是两份声明，未抽成单一端口/DTO。
- **R3-03 对外登录闭环**：内部签发端点默认关闭且只解决“私钥只在身份进程”；面向终端用户的登录/换 token 仍未定义，是否接外部 IdP 待裁决。
- **R1-04 空壳目录**：未删、未合并；Owner 未裁决。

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

uvx --from pip-audit pip-audit -r requirements.txt
  No known vulnerabilities found（自身包 ai-creative-media-industrial-os 不在 PyPI，跳过）

GitHub Actions run 46263300649（push c960098）
  success：lint-and-test / contract-check / fresh-cluster-bootstrap /
           image-build / permission-negative-tests / security-scan（6/6）
  其中 lint-and-test 在真实 PostgreSQL 上完成：
    ruff → mypy(240 files) → bootstrap roles → alembic upgrade head →
    pytest tests → alembic check → migration downgrade/upgrade 往返
```

## 4. 变更边界

- 已提交并推送到 `refactor/arch-audit-2026-11-29`；**未合并到 main**。
- CI 已跑通，但目标环境（staging/生产形态）的多实例、故障注入、备份恢复、性能 B/C 仍未执行。
- 未修改生产集群、未执行真实数据操作、未改已签署 ADR 正文。
- 未新增数据库迁移；`GateInstance` / 预算 reserve / 模型账本若落地，必须另走迁移与 Owner 签署。
- 空壳目录未删除；`docs/architecture/empty-directory-register.md` 仍为唯一现状表。
