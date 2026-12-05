"""应用配置（pydantic-settings 从环境变量加载）。

安全要求（红线 6「密钥不落日志」）：
- 敏感字段（密码、API Key、Secret）标记为 SecretStr，repr 与日志自动脱敏。
- 配置类不可变（frozen），避免运行时被篡改。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 进程角色（F05 进程密钥最小权限）：一个部署单元（进程）声明自己在平台中的
# 角色，据此只校验「该进程真正需要的密钥」。这是把进程职责差异显式建模为
# 配置维度，而非继续用一份进程无关的全局清单去迁就（否则 API/Relay 也会被
# 强迫持有身份签发私钥，与 auth_dependency 只用公钥验签自相矛盾）。
#   api                —— FastAPI 服务进程：持公钥验签，不持签发私钥。
#   relay              —— Outbox 投递进程：完全不碰身份密钥。
#   outbox_maintenance —— Outbox 运维 CLI：用 postgres 超级用户做 DDL。
#   identity           —— 身份签发服务：持私钥（+公钥）签发令牌。
#   qc_maintenance     —— 维护命令进程：只持维护登录身份，不碰任何业务域口令。
ProcessRole = Literal[
    "api",
    "relay",
    "outbox_maintenance",
    "identity",
    "generation",
    "qc",
    "qc_maintenance",
]

# 数据库角色配置项：环境变量名 → Settings 字段名（单一事实源）。
# 启动校验与迁移取角色名都从这张表/对应属性取，任何地方都不得写字面量
# 角色名——角色名可被环境变量改，字面量在「改过名字」的部署里要么 GRANT 到
# 不存在的角色使迁移中断，要么建出与配置不符的第二个角色（codex 评审 T5）。
_ROLE_FIELD_BY_ENV: dict[str, str] = {
    "POSTGRES_PROJECT_PLANNING_USER": "postgres_project_planning_user",
    "POSTGRES_ASSET_SERVICE_USER": "postgres_asset_service_user",
    "POSTGRES_PRODUCTION_PLANNING_USER": "postgres_production_planning_user",
    "POSTGRES_BUDGET_QUOTA_USER": "postgres_budget_quota_user",
    "POSTGRES_QC_GOVERNANCE_USER": "postgres_qc_governance_user",
    "POSTGRES_RELAY_USER": "postgres_relay_user",
    "POSTGRES_OUTBOX_OPS_USER": "postgres_outbox_ops_user",
    "POSTGRES_APP_USER": "postgres_app_user",
    # WP-03 维护四角色（迁移 c9d0e1f2a3b4 创建）。
    "POSTGRES_QC_MAINTENANCE_OWNER_USER": "postgres_qc_maintenance_owner_user",
    "POSTGRES_QC_MAINTENANCE_OPERATOR_USER": "postgres_qc_maintenance_operator_user",
    "POSTGRES_QC_MAINTENANCE_LOGIN_USER": "postgres_qc_maintenance_login_user",
    "POSTGRES_QC_WORKER_USER": "postgres_qc_worker_user",
    # WP-B 调度发现身份（迁移 a5b6c7d8e9f0 创建）。
    "POSTGRES_QC_SCHEDULER_USER": "postgres_qc_scheduler_user",
}


class Settings(BaseSettings):
    """全局应用配置。字段名对应 .env 中的大写变量名。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        frozen=True,
    )

    # 基础
    app_env: str = "development"
    app_version: str = "2.0.5"
    log_level: str = "INFO"
    # 当前进程的角色（决定生产启动时校验哪一份密钥清单）。默认 api：既有
    # 部署以 API 为主，未显式声明时按 API 语义处理，避免把签发私钥误要求到
    # 每个进程上。
    process_role: ProcessRole = "api"

    # 数据库（密钥脱敏）
    postgres_host: str = "localhost"
    postgres_port: int = 15432
    postgres_user: str = "postgres"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "ai_film_industrial"
    # 连接池预算：**每进程 6 个域池**（project/asset/production/budget/qc/ops），
    # 单池上限 = db_pool_size + db_max_overflow。默认值保持既有单机行为；容器/
    # 多副本部署必须按 `docs/perf/performance-acceptance-plan.md` 的公式显式下调，
    # 并用 `scripts/check_db_pool_budget.py` 对 PG `max_connections` 做容量校验。
    db_pool_size: int = 10
    db_max_overflow: int = 20
    # 应用角色（RLS 生效前提：非超级用户、NOBYPASSRLS）。应用与测试以该角色
    # 连接数据库，使 PostgreSQL RLS 行级安全真正执行（postgres 超级用户会
    # BYPASSRLS 导致 RLS 失效）。迁移 9e3b4c5d6e7f 创建该角色。
    postgres_app_user: str = "app_role"
    postgres_app_password: SecretStr = SecretStr("app_dev_password")
    # Outbox Relay 专用角色（F03 数据所有权：进程边界隔离）。Relay 只消费
    # outbox 事件并回写投递状态，不得持有任何业务 schema 的写权限；以独立
    # 角色连接，使「Relay 越界写业务表」在数据库层被拒绝，而非依赖代码自觉。
    postgres_relay_user: str = "outbox_relay_role"
    postgres_relay_password: SecretStr = SecretStr("relay_dev_password")
    # Outbox 运维角色（D6-9 死信人工重放）。与 relay 刻意分开：relay 只改投递
    # 元数据、无 outbox_events INSERT（否则可伪造任意业务事件），运维还要写
    # append-only 审计表。两个权限面合到一个角色，等于让「投递」顺带获得
    # 「伪造事件」或让「运维」顺带获得「投递」的能力。
    postgres_outbox_ops_user: str = "outbox_ops_role"
    postgres_outbox_ops_password: SecretStr = SecretStr("outbox_ops_dev_password")
    # 业务域角色（DATA-1 模块级角色隔离）。project_planning 与 asset_service
    # 各自独立角色 + 独立连接池，业务 schema 写权限严格隔离；共享基础设施
    # （outbox 写 / auth 读）两角色按需持有。迁移 8f3b2c1d4e5a 创建这些角色。
    postgres_project_planning_user: str = "project_planning_role"
    postgres_project_planning_password: SecretStr = SecretStr("project_planning_dev_password")
    postgres_asset_service_user: str = "asset_service_role"
    postgres_asset_service_password: SecretStr = SecretStr("asset_service_dev_password")
    # R16 三域拆分（迁移 a0b1c2d3e4f5 创建）：生产链 / 预算额度 / 质检治理。
    # 一域一角色一 schema 一连接池；跨域写越界在数据库层被拒绝，而不是靠代码自觉。
    postgres_production_planning_user: str = "production_planning_role"
    postgres_production_planning_password: SecretStr = SecretStr("production_planning_dev_password")
    postgres_budget_quota_user: str = "budget_quota_role"
    postgres_budget_quota_password: SecretStr = SecretStr("budget_quota_dev_password")
    postgres_qc_governance_user: str = "qc_governance_role"
    postgres_qc_governance_password: SecretStr = SecretStr("qc_governance_dev_password")
    # 维护四角色（WP-03 / 迁移 c9d0e1f2a3b4）。四者刻意不是「一个角色加权限」：
    #   owner     —— 维护对象的属主，只持有对象、不登录、不 BYPASSRLS；
    #   operator  —— 维护权限组，只作为成员关系的目标，不登录；
    #   login     —— 人的维护身份，唯一可登录的维护角色，operator 的成员；
    #   qc_worker —— 常规质检 Worker 的**历史**壳身份，已于 2026-11-27 退役
    #               （迁移 f2b3c4d5e6a7）。它本来就不是 operator 成员，
    #               也从未被任何进程连接；Worker 实际连的是 qc_governance 域池。
    #               配置键保留只为回放 e6a7b8c9d0e1（clean install 仍会读它）。
    # 之所以要 4 个而不是 2 个：权限组的成员关系是可审计事实（谁属于 operator），
    # 而「谁能登录」是可连接事实——合到一个角色上，这两件事就再也分不开。
    postgres_qc_maintenance_owner_user: str = "qc_maintenance_owner"
    postgres_qc_maintenance_operator_user: str = "qc_maintenance_operator"
    postgres_qc_maintenance_login_user: str = "qc_maintenance_login"
    postgres_qc_maintenance_login_password: SecretStr = SecretStr("qc_maintenance_dev_password")
    postgres_qc_worker_user: str = "qc_worker"
    postgres_qc_worker_password: SecretStr = SecretStr("qc_worker_dev_password")
    # 调度发现身份（WP-B / 迁移 a5b6c7d8e9f0）：唯一可登录、且**只能**调用
    # 零参发现函数 ``enumerate_due_tasks()`` 的身份。它不读投影、不读业务表、
    # 不做维护——「全域发现」是「全域授权」的反面，混成一个角色就等于把
    # 「知道有哪些租户待检」变成「能读全库」。
    postgres_qc_scheduler_user: str = "qc_scheduler"
    postgres_qc_scheduler_password: SecretStr = SecretStr("qc_scheduler_dev_password")

    # Redis（可能内嵌口令，按密钥处理，repr 不落明文）
    redis_url: SecretStr = SecretStr("redis://localhost:16379/0")

    # 限流（Redis 固定窗口）。默认开启：限流是保护性设施，宁可本地多一次
    # 连接尝试，也不要在生产漏配时静默无限流。后端不可用时按 fail-open 放行，
    # 并计入 rate_limit_backend_errors_total。
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    rate_limit_window_seconds: int = 60
    # 限流后端熔断（压测实测暴露：Redis 不可达时每请求固定阻塞一个
    # socket_connect_timeout 才 fail-open，降级比不降级更糟）。
    # 连续失败达阈值后 OPEN，冷却期满半开探测；0 表示关闭熔断
    # （与 webhook 端点熔断同一口径：用 0 表达关闭，不另加 enabled 开关）。
    # 默认 3 而非 5：同机/VPC 的 Redis 连续 3 次失败基本可判定后端已死，
    # 每多一次阈值就多付一个完整连接超时。
    rate_limit_circuit_failure_threshold: int = 3
    rate_limit_circuit_recovery_seconds: float = 30.0

    # 就绪探针（GET /readyz）。探针要回答「现在能不能接流量」，每次真探测
    # 两个域连接池约 90ms；编排系统按秒级轮询时这会变成可观负载，且并发探测
    # 会与业务抢连接。缓存 TTL 让探测频率与请求频率解耦。
    # 失败结果**同样缓存**：数据库挂掉时探测成本最高（要等超时），不缓存
    # 会让探针成为把连接池彻底打满的最后一根稻草。
    readiness_cache_ttl_seconds: float = 1.0
    readiness_timeout_seconds: float = 2.0

    # Outbox relay（R06 消费端，workers/relay）。批量与节奏按积压调，不做自适应：
    # 自适应调节会把「行为随负载变化」引入排障面，当前规模用固定参数更可控。
    outbox_relay_batch_size: int = 100
    outbox_relay_interval_seconds: float = 5.0
    # Relay 指标抓取端口（Prometheus pull）。只绑 127.0.0.1，不暴露公网；
    # 0 表示关闭（本地单测/一次性排空不需要起线程）。
    outbox_relay_metrics_port: int = 9101
    # QC Worker 指标抓取端口；0 表示关闭（--once / --sweep 不启动）。
    qc_metrics_port: int = 9102

    # 外发 webhook（relay 的下游）。URL 为空 = 不注册处理器，事件保持未投递：
    # 「没有下游」必须表现为积压，而不是把事件标成已投递。
    # 配了 URL 就必须配密钥：无签名的外发端点等于任何人都能伪造事件。
    outbox_webhook_url: str = ""
    outbox_webhook_secret: SecretStr = SecretStr("")
    outbox_webhook_timeout_seconds: float = 5.0
    # 端点熔断（R9）：连续失败达到阈值后 OPEN，冷却期满半开探测。
    # 与事件级退避+死信分层：退避解决「单条事件重试」，熔断解决「下游整体
    # 故障时新事件不再逐条撞墙」。0 表示关闭熔断（退化永远放行）。
    outbox_webhook_circuit_failure_threshold: int = 5
    outbox_webhook_circuit_recovery_seconds: float = 30.0

    # 错误码目录（GET /errors/{code}）。它是内部调试面，不是公共 API：
    # - 默认关闭（false），关闭时一律返回 NOT_FOUND，与未知错误码不可区分；
    # - 关闭状态下要访问需配置 ERRORS_CATALOG_TOKEN 并带 X-Internal-Token 头；
    # - 不再用 app_env 判断：环境名写错就把内部面暴露出去，这个开关必须显式。
    errors_catalog_public: bool = False
    errors_catalog_token: SecretStr = SecretStr("")

    # 对象存储
    s3_endpoint_url: str = ""
    s3_access_key_id: SecretStr = SecretStr("")
    s3_secret_access_key: SecretStr = SecretStr("")
    s3_bucket: str = "ai-film-assets"

    # Temporal
    temporal_host: str = "localhost"
    temporal_port: int = 7233

    # 消息队列
    mq_url: SecretStr = SecretStr("")

    # 模型网关（双模式计费）
    model_gateway_billing_mode: str = "USER_OWN_KEY"
    model_gateway_api_key: SecretStr = SecretStr("")
    # 网关地址：留空表示「不接真网关」，生成 Worker 以 UnconfiguredExecutor
    # 诚实失败（ADR-R12：无实现时强制配置只会阻止启动，不会让功能可用）。
    # 填了地址就必须同时填 KEY，否则属于配置矛盾，装配时 fail-closed。
    model_gateway_base_url: str = ""
    # 协议形态：只实现 openai_compatible（同步 POST {base}/images/generations）。
    # 保留该配置是为了 fail-closed：未知值必须在装配期报错，不能静默落到默认实现。
    model_gateway_protocol: str = "openai_compatible"
    # 请求未指定 model 时的默认值。预算按模型计价，因此这是计价口径的一部分。
    model_gateway_default_model: str = ""
    model_gateway_timeout_seconds: float = 120.0
    # b64_json 少一次下载往返；url 更适合大文件。两者都支持，由部署选。
    model_gateway_response_format: str = "b64_json"
    model_gateway_max_artifact_bytes: int = 256 * 1024 * 1024

    # 产物存储（P1-07：受控定位符 + 内容寻址，不暴露文件系统路径）
    # local 是当前唯一实现；s3 端点配置已存在但适配器未实现，配成 s3 会
    # 在装配时明确报错，而不是静默回落到本地（那会让「产物在哪」变成谜）。
    storage_backend: str = "local"
    storage_local_root: str = ""
    storage_max_object_bytes: int = 256 * 1024 * 1024

    # 生成产物默认类型与尺寸。理论上应由生产路由 / 约束快照给出，但两者的
    # 解析尚未建模，因此先用配置默认值，并在交接单里登记为已知缺口。
    generation_default_media_type: str = "image/png"
    generation_default_size: str = ""

    # 内联提示词准入（ADR-R47 §3 的生产准入闭合）。
    # ``inline:<正文>`` 让调用方自带提示词，绕过 ShotSpec→GenerationSpec 派生，
    # 也就绕过了冻结输入、规格摘要与「同一任务不同时刻生成不同内容」的防线。
    # 它只服务 E2E / 本地联调，因此：
    #   - 默认关闭（false），生产任务必须省略 prompt_ref 由系统派生；
    #   - 显式开启也不足以在生产环境放行，见 ``inline_generation_allowed``。
    # 开关必须显式：不按环境名自动推断，环境名写错时不能顺带把旁路打开。
    allow_inline_generation: bool = False

    @property
    def inline_generation_allowed(self) -> bool:
        """内联生成是否可用：显式开启 **且** 非生产环境。

        生产硬关是第二道闸，而不是第一道的替代：``allow_inline_generation``
        被误配成 true 时，生产环境仍然拒绝。反方向（生产环境写错成 "prod"）
        不能靠这里兜住——那正是「开关必须显式」的原因，默认值必须是 false。
        """
        return bool(self.allow_inline_generation) and self.app_env != "production"

    # 身份治理（决策 4：RS256 JWT）
    # issuer / audience 严格校验，拒绝跨服务令牌；密钥来源默认从环境变量
    # 加载 PEM（生产应从密钥管理服务注入，见 services/identity_issuance）。
    identity_issuer: str = "ai-film-identity"
    identity_audience: str = "ai-film-api"
    identity_access_token_ttl_seconds: int = 900
    # 私钥 PEM（签发用，仅身份服务持有；API 层不接触）。生产环境必填。
    identity_private_key_pem: SecretStr = SecretStr("")
    # 公钥 PEM（验签用，可安全分发）。生产环境必填。
    identity_public_key_pem: SecretStr = SecretStr("")
    # 内部令牌签发端点的调用者共享密钥。为空＝端点默认关闭（fail-closed），
    # 不是“无鉴权也能签发”。生产若启用签发端点，必须注入该密钥。
    identity_token_issuance_secret: SecretStr = SecretStr("")
    # 身份服务进程监听地址（workers/identity 的 JWKS 端点）。
    # 与 API 分开端口：同镜像不同 entrypoint，避免与业务面抢 8000。
    identity_host: str = "0.0.0.0"
    identity_port: int = 8100

    # 可观测
    otel_exporter_otlp_endpoint: str = ""
    otel_exporter_otlp_insecure: bool = False
    otel_service_name: str = "ai-film-industrial-platform"

    # 生产环境强制非空的敏感字段（密钥不落日志，且严禁空密钥误上线）。
    # 约定：这些字段在 production 下必须显式配置真实值，否则拒绝启动。
    #
    # P3-6：这里只列**真有实现**的依赖。此前把 s3_access_key_id /
    # s3_secret_access_key / mq_url / model_gateway_api_key 也列为必需，
    # 但全仓不存在任何 S3/MQ/模型网关实现——强制配置等于逼迫运维填假值，
    # 而"填了假值就能过"的检查不构成保护。等对应适配器落地时再把它们
    # 连同实现一起加回（契约先登记、再实现）。
    #
    # F05（进程密钥最小权限）：清单按 process_role 分列，不再全局一刀切。
    # 每个进程只校验自己真正需要的密钥——API 只持公钥验签（不持签发私钥）、
    # Relay 完全不碰身份密钥、运维 CLI 用 postgres 超级用户做 DDL、只有
    # identity 签发方持私钥。新增进程/密钥时在矩阵里加一行/一列即可，而不是
    # 继续在单一清单上堆字段（那正是 KEYS-1/KEYS-2 债务的结构性来源）。
    _PRODUCTION_REQUIRED_SECRETS_BY_PROCESS: dict[ProcessRole, tuple[tuple[str, str], ...]] = {
        "api": (
            ("postgres_project_planning_password", "POSTGRES_PROJECT_PLANNING_PASSWORD"),
            ("postgres_asset_service_password", "POSTGRES_ASSET_SERVICE_PASSWORD"),
            # R16 三域拆分后 API 以五个域角色连接，生产环境这六个值必须显式提供；
            # 缺一项就是「某个池用默认开发口令连生产库」——静默降级，必须 fail-closed。
            (
                "postgres_production_planning_password",
                "POSTGRES_PRODUCTION_PLANNING_PASSWORD",
            ),
            ("postgres_budget_quota_password", "POSTGRES_BUDGET_QUOTA_PASSWORD"),
            ("postgres_qc_governance_password", "POSTGRES_QC_GOVERNANCE_PASSWORD"),
            # D6-9：API 持有运维连接池（受权重放端点），口令必须显式提供；
            # 缺省时以仓库里的开发口令连生产库 = 静默降级，必须 fail-closed。
            ("postgres_outbox_ops_password", "POSTGRES_OUTBOX_OPS_PASSWORD"),
            ("identity_public_key_pem", "IDENTITY_PUBLIC_KEY_PEM"),
        ),
        "relay": (("postgres_relay_password", "POSTGRES_RELAY_PASSWORD"),),
        "outbox_maintenance": (("postgres_password", "POSTGRES_PASSWORD"),),
        # KEYS-3：identity 签发方是独立进程，只持私钥并对外提供 JWKS——
        # 它不连接数据库（workers/identity 零 DB import），因此不要求任何
        # postgres 口令；app_role 仅作为遗留兼容路径由测试/工具显式使用。
        "identity": (
            ("identity_private_key_pem", "IDENTITY_PRIVATE_KEY_PEM"),
            ("identity_public_key_pem", "IDENTITY_PUBLIC_KEY_PEM"),
        ),
        # 生成 Worker 只连 production_planning 域（任务表与租约都在那），
        # 因此只需要这一个口令：多给一个就是多一份可被泄漏的凭证。
        "generation": (
            (
                "postgres_production_planning_password",
                "POSTGRES_PRODUCTION_PLANNING_PASSWORD",
            ),
        ),
        # QC Worker 连两个域：qc_governance 存队列与租约，asset_service 读资产
        # 并登记 QC 报告（报告只能经资产域服务层创建，不能由 Worker 直接插表）。
        "qc": (
            ("postgres_qc_governance_password", "POSTGRES_QC_GOVERNANCE_PASSWORD"),
            ("postgres_asset_service_password", "POSTGRES_ASSET_SERVICE_PASSWORD"),
            # WP-B：QC Worker 进程新增调度发现池。它虽然是「只能发现」的身份，
            # 仍然是一份可登录凭证——缺省时拿仓库里的开发口令去连生产库，
            # 就是「看起来隔离了、实际共享口令」的静默降级，必须 fail-closed。
            ("postgres_qc_scheduler_password", "POSTGRES_QC_SCHEDULER_PASSWORD"),
        ),
        # 维护命令进程：只有维护登录身份一份凭证——它不连 qc_governance
        # （读不到任务表）、不连 asset_service（不登记报告）、也不做发现。
        # 故意不给它业务域口令：多给一份就是多一条「顺手读一下」的路径。
        "qc_maintenance": (
            (
                "postgres_qc_maintenance_login_password",
                "POSTGRES_QC_MAINTENANCE_LOGIN_PASSWORD",
            ),
        ),
    }

    def validate_process_requirements(self) -> None:
        """校验「本进程在生产环境必需的密钥」，缺失即拒绝启动（fail-closed）。

        为什么是**显式方法**而不是 ``model_validator``（F05/KEYS-1 根因修正）：
        构造 Settings 只是「读配置」这一件事，它并不代表「本进程宣告了身份」。
        把生产密钥校验塞进 model_validator，会让**任何**读取配置的地方（DSN
        构造、分区护栏、alembic env）都隐式承担 api 进程的密钥要求——relay
        进程构造自己的 DSN 时，只因内部调了一次配置读取，就被要求持有 API 的
        身份公钥，于是启动失败。这是「配置读取」与「进程身份校验」耦合造成的
        跨进程越界（审查 P1-04 / R7 的根因）。

        现在职责分开：
        - ``Settings()`` / ``get_settings()`` = 纯配置读取，无进程语义；
        - 进程入口经 ``get_process_settings(role)`` 声明身份，本方法在那一刻
          按该角色的清单校验，缺密钥仍拒绝启动（fail-closed 不变）。

        由 ``tests/unit/test_process_entrypoints.py`` 保证每个进程入口都走
        ``get_process_settings``，不会因为「忘了校验」而静默放行。
        """
        if self.app_env != "production":
            return
        required = self._PRODUCTION_REQUIRED_SECRETS_BY_PROCESS[self.process_role]
        missing: list[str] = []
        for field_name, env_name in required:
            value = getattr(self, field_name)
            secret = value.get_secret_value() if isinstance(value, SecretStr) else value
            if not secret:
                missing.append(env_name)
        if missing:
            raise ValueError(
                f"生产环境（APP_ENV=production，PROCESS_ROLE={self.process_role}）"
                "缺少必需密钥，拒绝启动：" + ", ".join(missing)
            )
        # 显式拒绝开发默认值：各角色口令若取自仓库里的开发默认值，生产环境
        # 的数据库角色口令即「可预测」，RLS 边界形同虚设。清单收敛为模块级
        # DEVELOPMENT_DEFAULT_PASSWORDS（单一事实源）；按进程角色判断——只有
        # 真正使用该角色的进程才校验其默认口令，避免 outbox_maintenance（走
        # postgres 超级用户）被无关角色的密码牵制。**迁移路径不声明进程身份、
        # 不走本方法**：建角色的迁移必须显式调用 reject_development_default_password。
        for field_name, env_name in required:
            default = DEVELOPMENT_DEFAULT_PASSWORDS.get(field_name)
            if default and getattr(self, field_name).get_secret_value() == default:
                raise ValueError(
                    "生产环境（APP_ENV=production）不得使用开发默认数据库密码"
                    f" {default}（{env_name}），请由部署系统注入独立密码。"
                )

    @model_validator(mode="after")
    def _require_distinct_database_roles(self) -> Settings:
        """业务域角色名必须互不相同（P2-02：架构边界不能靠配置巧合成立）。

        三个角色名都可通过环境变量改：若部署时把 project_planning 与
        asset_service 配成同一个名字，DATA-1 的「模块级角色隔离」会在配置层
        静默失效——迁移照常建角色、服务照常启动、CI 全绿，实际上两个业务域
        共用一套权限。这种失效无法在运行期被发现（权限看起来「都通」），
        只能在启动期拒绝。

        与进程身份无关（任何读配置的地方都该看到同一个约束），故放在构造期。
        """
        roles = {
            env_name: getattr(self, field_name)
            for env_name, field_name in _ROLE_FIELD_BY_ENV.items()
        }
        seen: dict[str, str] = {}
        for env_name, role in roles.items():
            if role in seen:
                raise ValueError(
                    f"数据库角色名重复：{seen[role]} 与 {env_name} 都是 {role!r}。"
                    "域角色必须互不相同，否则模块级角色隔离（DATA-1）在配置层失效。"
                )
            seen[role] = env_name
        return self

    @model_validator(mode="after")
    def _require_positive_db_pool(self) -> Settings:
        """连接池参数必须为正：0 会让 SQLAlchemy 拒绝创建池，负值更不可解释。

        这里不做「总预算是否超过 PG max_connections」的判定——那需要部署拓扑
        （副本数）与目标库的实际上限，属于部署侧校验；由
        ``scripts/check_db_pool_budget.py`` 用同一份 Settings 计算并失败退出。
        """
        if self.db_pool_size <= 0:
            raise ValueError(f"DB_POOL_SIZE 必须为正：{self.db_pool_size}")
        if self.db_max_overflow < 0:
            raise ValueError(f"DB_MAX_OVERFLOW 不能为负：{self.db_max_overflow}")
        return self

    @model_validator(mode="after")
    def _require_sane_resilience_params(self) -> Settings:
        """熔断与探针参数必须自洽（开着保护设施却给了不可能生效的参数）。

        这类配置错误的特点是**不报错地失效**：阈值写 0 以为「更保守」，
        实际是「永不熔断」；TTL 写 0 以为「总是最新」，实际是「每请求都真打
        数据库」。启动期拒绝，比上线后靠压测发现便宜得多。
        """
        circuits = (
            (
                "限流后端",
                self.rate_limit_circuit_failure_threshold,
                self.rate_limit_circuit_recovery_seconds,
            ),
            (
                "webhook 端点",
                self.outbox_webhook_circuit_failure_threshold,
                self.outbox_webhook_circuit_recovery_seconds,
            ),
        )
        for name, threshold, recovery in circuits:
            if threshold < 0:
                raise ValueError(f"{name}熔断阈值不能为负（0 表示关闭熔断）：{threshold}")
            if threshold > 0 and recovery <= 0:
                raise ValueError(f"{name}熔断已开启（阈值 {threshold}）但冷却期 <= 0：{recovery}")
        if self.readiness_cache_ttl_seconds < 0:
            raise ValueError(
                "READINESS_CACHE_TTL_SECONDS 不能为负（0 表示不缓存）："
                f"{self.readiness_cache_ttl_seconds}"
            )
        if self.readiness_timeout_seconds <= 0:
            raise ValueError(
                f"READINESS_TIMEOUT_SECONDS 必须 > 0：{self.readiness_timeout_seconds}"
            )
        return self

    @model_validator(mode="after")
    def _require_webhook_secret_with_url(self) -> Settings:
        """配了 webhook URL 却不配密钥时拒绝启动（所有环境，不只生产）。

        理由：无签名的外发端点无法被消费方区分「平台发的」与「别人伪造的」，
        这类配置错误一旦上线就是安全隐患，因此在启动期直接失败，而不是留在
        运行期靠人发现。

        注意：这条校验**与进程身份无关**（任何进程只要配了 URL 就必须配密钥），
        因此保留在构造期，不随 ``validate_process_requirements`` 一起外移。
        """
        if self.outbox_webhook_url and not self.outbox_webhook_secret.get_secret_value():
            raise ValueError(
                "配置了 OUTBOX_WEBHOOK_URL 但缺少 OUTBOX_WEBHOOK_SECRET："
                "拒绝启动未经签名的事件外发。"
            )
        return self


# 开发默认数据库口令清单（**单一事实源**）：进程校验与建角色迁移共用。
# 这些口令以明文入库（供本地/测试开箱即用）；若带入生产，RLS 应用角色 /
# Relay 角色 / 域角色的口令即「可预测」，角色隔离形同虚设。因此两层都拒绝：
# - 进程层：``Settings.validate_process_requirements``（按角色清单命中时）；
# - 迁移层：建角色的迁移显式调用 :func:`reject_development_default_password`
#   （迁移经裸 ``get_settings()`` 读配置、不声明进程身份，进程层不会触发）。
DEVELOPMENT_DEFAULT_PASSWORDS: dict[str, str] = {
    "postgres_app_password": "app_dev_password",
    "postgres_relay_password": "relay_dev_password",
    "postgres_project_planning_password": "project_planning_dev_password",
    "postgres_asset_service_password": "asset_service_dev_password",
    "postgres_outbox_ops_password": "outbox_ops_dev_password",
}


def reject_development_default_password(settings: Settings, field_name: str, env_name: str) -> None:
    """生产环境拒绝以开发默认口令创建/同步数据库角色（迁移层守卫）。

    建角色的迁移（9e3b4c5d6e7f / 7a8b9c0d1e2f / 8f3b2c1d4e5a）经裸
    ``get_settings()`` 读取配置，不声明进程身份，进程层校验不会触发；
    必须在取口令处显式调用本函数（fail-closed）。仅拒绝「值 == 开发默认」，
    不要求非空——空值由迁移自身的缺省拒绝兜底。
    """
    if settings.app_env != "production":
        return
    default = DEVELOPMENT_DEFAULT_PASSWORDS.get(field_name)
    if default and getattr(settings, field_name).get_secret_value() == default:
        raise RuntimeError(
            "生产环境（APP_ENV=production）不得使用开发默认数据库密码"
            f" {default}（{env_name}），请由部署系统注入独立密码。"
        )


@lru_cache
def get_settings() -> Settings:
    """获取配置单例（**纯配置读取**，不承担任何进程身份语义）。

    与 ``get_process_settings`` 的分工（审查 P1-04 根因）：
    - 本函数只负责把环境变量读成 Settings，供 DSN 构造、分区护栏、alembic
      env 等**基础设施代码**使用。它不做生产密钥校验——否则每个读配置的地方
      都会被迫持有 api 进程的密钥，正是 relay/运维进程「启动即失败」的结构性
      来源。
    - 需要「本进程缺密钥就拒绝启动」的**进程入口**必须用
      ``get_process_settings(role)``，那条路径才会执行
      ``validate_process_requirements()``。
    """
    return Settings()


@lru_cache
def get_process_settings(process_role: ProcessRole) -> Settings:
    """按进程角色获取配置单例，并**在该进程边界**执行生产密钥校验。

    为什么不用全局 ``get_settings()`` 加环境变量兜底：进程角色是**进程身份的
    一部分**，不该依赖部署方「记得设 PROCESS_ROLE」才能正确——那正是 F05 债务
    的结构性来源（配置对进程身份无知）。由进程入口显式调用本函数，把「我是谁」
    从环境变量猜测提升为代码契约：relay 入口必然以 relay 角色构造配置，
    outbox_maintenance 必然以 outbox_maintenance 角色构造，杜绝默认值误套。

    fail-closed 的位置也一并说清：构造完成后立刻按该角色的必需密钥清单校验，
    缺失即 ``ValueError``（拒绝启动）。校验发生在**声明身份的那一刻**，而不是
    每次读配置的时刻——后者会让基础设施代码替业务进程背密钥要求。
    """
    settings = Settings(process_role=process_role)
    settings.validate_process_requirements()
    return settings
