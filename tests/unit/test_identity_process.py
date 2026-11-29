"""身份签发进程（workers/identity）的进程契约测试（KEYS-3）。

验收点（对应 contracts/security_boundary.yaml 的 KEYS-3）：
1. 身份进程能独立启动（import 即完成进程身份声明 + 密钥校验）；
2. JWKS 端点只发布公钥，响应文本中不出现任何私钥材料；
3. 签发能力（get_key_store，持私钥）只出现在身份进程这一侧——API 侧
   验签仓储结构上没有私钥（由 tests/unit/test_identity_public_store.py 断言），
   架构闸门 R4 负责阻止 apps 层 import 签发模块。

这些断言不需要真实 PostgreSQL：身份进程不连业务库（只持密钥、发公钥）。
"""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from packages.identity.jwt_core import decode_token
from services.identity_issuance import get_key_store
from workers.identity.app import app, settings


async def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://identity")


async def test_health_reports_signing_kid() -> None:
    """存活探针报告当前签发 kid（证明进程内密钥可用，而非空转）。"""
    async with await _client() as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "identity"
    assert body["signing_kid"]


async def test_jwks_exposes_public_keys_only() -> None:
    """JWKS 只含公钥参数（kty/kid/n/e），不含私钥参数（d/p/q/dp/dq/qi）。"""
    async with await _client() as client:
        resp = await client.get("/.well-known/jwks.json")
    assert resp.status_code == 200
    assert resp.headers["cache-control"] == "no-store"

    document = resp.json()
    assert document["keys"], "JWKS 不能为空：验签方需要公钥"
    for jwk in document["keys"]:
        assert jwk["kty"] == "RSA"
        assert jwk["kid"]
        for private_param in ("d", "p", "q", "dp", "dq", "qi"):
            assert private_param not in jwk, f"JWKS 泄露私钥参数 {private_param}"


async def test_jwks_is_the_authority_for_the_signing_key() -> None:
    """JWKS 的公钥与被签发令牌所用私钥同源（kid 对齐，轮换不脱节）。"""
    async with await _client() as client:
        resp = await client.get("/.well-known/jwks.json")
    kids = {jwk["kid"] for jwk in resp.json()["keys"]}
    assert get_key_store().current.kid in kids


async def test_private_key_material_never_in_http_response() -> None:
    """响应文本不得含私钥 PEM 片段（红线：密钥不落日志/不落响应）。"""
    private_pem = get_key_store().current.private_pem.decode("utf-8")
    # 取私钥正文的一段非公开片段做比对（PEM 头本身是公开格式，不能当指纹）。
    fingerprint = private_pem.splitlines()[1][:32]
    assert fingerprint

    async with await _client() as client:
        jwks_text = (await client.get("/.well-known/jwks.json")).text
        health_text = (await client.get("/health")).text
    assert fingerprint not in jwks_text
    assert fingerprint not in health_text
    assert json.loads(jwks_text)
    assert "BEGIN" not in json.dumps(json.loads(jwks_text))


async def test_token_endpoint_is_fail_closed_without_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """未配置共享密钥时，内部签发端点必须不可用，而不是无鉴权签发。"""
    monkeypatch.setattr("workers.identity.app._issuance_secret", lambda: "")
    async with await _client() as client:
        resp = await client.post(
            "/internal/token",
            json={
                "subject_id": "user-1",
                "tenant_id": str(uuid4()),
                "roles": ["导演"],
            },
        )
    assert resp.status_code == 503


async def test_token_endpoint_rejects_wrong_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("workers.identity.app._issuance_secret", lambda: "s3cret")
    async with await _client() as client:
        resp = await client.post(
            "/internal/token",
            headers={"X-Identity-Issuance-Secret": "wrong"},
            json={
                "subject_id": "user-1",
                "tenant_id": str(uuid4()),
                "roles": ["导演"],
            },
        )
    assert resp.status_code == 401


async def test_token_endpoint_issues_verified_principal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """持共享密钥的调用方能拿到可被公钥验签、claims 完整的令牌。"""
    monkeypatch.setattr("workers.identity.app._issuance_secret", lambda: "s3cret")
    tenant = uuid4()
    org = uuid4()
    async with await _client() as client:
        resp = await client.post(
            "/internal/token",
            headers={"X-Identity-Issuance-Secret": "s3cret"},
            json={
                "subject_id": "user-1",
                "tenant_id": str(tenant),
                "roles": ["导演"],
                "capabilities": ["production.gate.approve"],
                "organization_id": str(org),
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == settings.identity_access_token_ttl_seconds
    principal = decode_token(
        body["access_token"],
        public_pem=get_key_store().current.public_pem,
        issuer=settings.identity_issuer,
        audience=settings.identity_audience,
    )
    assert principal.subject_id == "user-1"
    assert principal.tenant_id == tenant
    assert principal.roles == frozenset({"导演"})
    assert principal.capabilities == frozenset({"production.gate.approve"})
    assert principal.organization_id == org
