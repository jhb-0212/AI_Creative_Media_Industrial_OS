"""身份签发进程（workers/identity）——KEYS-1 S3 的物理进程落点。

进程职责（最小闭环，与 KEYS-1 决策 3 一致）：
- 持**签发私钥**（部署事实：私钥只注入本进程）；
- 对外提供 JWKS（公钥权威分发通道），供 API/网关按 kid 取公钥验签；
- 提供**默认关闭**的内部 token 签发端点：只有显式配置
  ``IDENTITY_TOKEN_ISSUANCE_SECRET`` 且调用方持有该共享密钥时才可用。

为什么不默认开放 token 端点
---------------------------
签发端点一旦无鉴权暴露，任何人都能给自己签管理员令牌，比“没有端点”
更危险。因此它不是一个公开 HTTP 面，而是内部授权服务的受控入口：
未配置共享密钥时直接 503（fail-closed），配置后也必须携带
``X-Identity-Issuance-Secret``。真正的对外登录/换 token 仍应由上游
Authorization Service 完成，本端点只解决“签发能力物理上只在身份进程”
这个根因。

为什么需要它（根因）：此前签发逻辑虽已迁到 services/identity_issuance、
验签方结构上零依赖私钥（R4 闸门强制），但两者仍编译进**同一个镜像、同一个
进程**——私钥边界靠「进程配置清单」这一约定挡，而红线禁止「用配置声明代替
运行时隔离」。本进程让「私钥只在身份进程内」成为部署事实。

分层：workers 只能依赖 packages/services（architecture_check R2/R1），
因此本进程壳 import services.identity_issuance 是合法方向；apps 层被 R4
禁止 import 签发模块，验签方只能拿公钥。
"""

from __future__ import annotations

import hmac

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from packages.shared.config import get_process_settings
from packages.shared.logging import get_logger, setup_logging
from services.identity_issuance import get_key_store, issue_token

# 进程身份在**入口导入时**声明并校验：identity 角色要求私钥 + 公钥，
# 生产缺任一即拒绝启动（fail-closed）。这是 KEYS-1/KEYS-2 的落点，不是
# 靠部署方记得设置环境变量。
settings = get_process_settings("identity")
setup_logging(settings.log_level)
logger = get_logger("workers.identity")

app = FastAPI(
    title="AI Creative Media Industrial OS — Identity",
    version=settings.app_version,
    description=(
        "身份签发进程：持私钥，提供 JWKS 公钥分发；内部 token 签发端点默认关闭，"
        "仅在配置共享密钥后可用"
    ),
)


class TokenRequest(BaseModel):
    """内部签发请求；不接受调用方指定 issuer/audience/ttl。"""

    subject_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=64)
    roles: list[str] = Field(min_length=1)
    capabilities: list[str] = Field(default_factory=list)
    organization_id: str | None = Field(default=None, max_length=64)


def _issuance_secret() -> str:
    """读取内部签发共享密钥；单独成函数以便测试注入，不改变生产读取路径。"""
    return settings.identity_token_issuance_secret.get_secret_value()


@app.post("/internal/token", tags=["internal"])
async def mint_token(
    body: TokenRequest,
    x_identity_issuance_secret: str = Header(default=""),
) -> dict[str, str | int]:
    """内部签发访问令牌（共享密钥鉴权；未配置密钥时 fail-closed）。

    这是授权服务的内部入口，不是面向终端用户的登录端点。令牌本身不回写
    日志；只记录 subject/tenant 用于审计对账。
    """
    configured = _issuance_secret()
    if not configured:
        raise HTTPException(status_code=503, detail="identity token issuance is not configured")
    if not hmac.compare_digest(configured, x_identity_issuance_secret):
        raise HTTPException(status_code=401, detail="invalid issuance credential")

    token = issue_token(
        subject_id=body.subject_id,
        tenant_id=body.tenant_id,
        roles=list(body.roles),
        capabilities=list(body.capabilities),
        organization_id=body.organization_id,
    )
    logger.info(
        "identity token issued",
        extra={
            "subject_id": body.subject_id,
            "tenant_id": body.tenant_id,
            "role_count": len(body.roles),
            "capability_count": len(body.capabilities),
        },
    )
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": settings.identity_access_token_ttl_seconds,
    }


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """存活探针：只证明进程能应答与密钥可用，不触碰外部依赖。

    密钥不可用（开发环境随机生成失败 / 生产配置错误）时构造 KeyStore 会抛错，
    此处即表现为 500——「身份进程没有可用签名密钥」必须显式暴露，而不是
    起一个空转的进程让验签方拿到空 JWKS。
    """
    key_store = get_key_store()
    return {
        "status": "ok",
        "service": "identity",
        "version": settings.app_version,
        "signing_kid": key_store.current.kid,
    }


@app.get("/.well-known/jwks.json", tags=["system"], include_in_schema=False)
async def jwks() -> JSONResponse:
    """JWKS（仅公钥）——验签方获取/轮换公钥的唯一权威通道。

    不进 OpenAPI 业务契约（与 /health、/metrics 同属系统面）：OpenAPI 草案
    由 Action Registry 派生，操作数必须等于业务 Action 数（freeze_manifest
    的 parity 校验）；JWKS 是密钥分发，不是业务动作，登记进去会破坏
    「OpenAPI == Actions」这条派生关系。
    """
    document = get_key_store().jwks()
    # 明确禁止缓存：轮换后验签方必须能立刻取到新公钥；缓存策略交给调用方
    # 的本地 kid 缓存（未命中 kid 时回源），而不是让中间层缓存旧文档。
    return JSONResponse(
        content=document,
        headers={"Cache-Control": "no-store"},
    )
