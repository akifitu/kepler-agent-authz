"""TokenMinter tests: ensure every delegated JWT carries the claims the
Gateway and PDP rely on (iss/aud/act/approval_id/resource/max_uses/jti)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from authlib.jose import JsonWebToken

from services.auth_server.app.domain.models import Agent, Consent


pytestmark = pytest.mark.asyncio


def _agent() -> Agent:
    return Agent(
        client_id="agent-test",
        client_secret_hash="x",
        client_name="Test Agent",
        provider="test",
        version="1.0",
        model="gpt-test",
        allowed_scopes=["schedule.read"],
        risk_tier_cap="low",
        trust_tier="tier1",
        is_active=True,
    )


def _consent() -> Consent:
    now = datetime.now(UTC)
    return Consent(
        consent_id="consent-test-123",
        user_id="user-alice",
        agent_client_id="agent-test",
        scope=["schedule.read"],
        action=None,
        resource=None,
        risk_tier_allowed="low",
        status="active",
        granted_at=now,
        expires_at=now + timedelta(hours=1),
        max_uses=50,
        current_uses=0,
    )


async def test_mint_produces_decodable_jwt(token_minter):
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=_consent(),
        risk_tier="low",
        scope_list=["schedule.read"],
        ttl_seconds=300,
        max_uses=50,
    )
    assert result.jwt.count(".") == 2
    claims = JsonWebToken(algorithms=["EdDSA"]).decode(result.jwt, token_minter.keys.jwks())
    assert claims["iss"] == "http://auth-unit-test"
    assert claims["aud"] == "kepler-gateway"
    assert claims["sub"] == "user-alice"


async def test_mint_delegation_carries_act_claim(token_minter):
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=_consent(),
        risk_tier="low",
        scope_list=["schedule.read"],
        ttl_seconds=300,
        max_uses=50,
    )
    claims = JsonWebToken(algorithms=["EdDSA"]).decode(result.jwt, token_minter.keys.jwks())
    assert claims["sub"] == "user-alice"
    assert claims["act"]["sub"] == "agent-test"
    assert claims["act"]["agent_version"] == "1.0"
    assert claims["act"]["agent_model"] == "gpt-test"
    # Delegation, not impersonation: the agent never becomes the subject.
    assert claims["sub"] != claims["act"]["sub"]


async def test_mint_high_risk_attaches_resource_and_approval(token_minter):
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=_consent(),
        risk_tier="high",
        scope_list=["course.add"],
        ttl_seconds=120,
        max_uses=1,
        action="course.add",
        resource={"type": "course", "course_id": "21460"},
        approval_id="auth-req-xyz",
    )
    claims = JsonWebToken(algorithms=["EdDSA"]).decode(result.jwt, token_minter.keys.jwks())
    assert claims["action"] == "course.add"
    assert claims["resource"]["course_id"] == "21460"
    assert claims["approval_id"] == "auth-req-xyz"
    assert claims["risk_tier"] == "high"
    assert claims["max_uses"] == 1


async def test_mint_consent_and_jti_propagate(token_minter):
    consent = _consent()
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=consent,
        risk_tier="low",
        scope_list=["schedule.read"],
        ttl_seconds=300,
        max_uses=50,
    )
    claims = JsonWebToken(algorithms=["EdDSA"]).decode(result.jwt, token_minter.keys.jwks())
    assert claims["consent_id"] == consent.consent_id
    assert claims["jti"] == result.payload.jti
    assert claims["jti"]  # uuid-ish, non-empty


async def test_mint_ttl_respected(token_minter):
    before = int(datetime.now(UTC).timestamp())
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=_consent(),
        risk_tier="low",
        scope_list=["schedule.read"],
        ttl_seconds=120,
        max_uses=50,
    )
    after = int(datetime.now(UTC).timestamp())
    assert before + 120 <= result.payload.exp <= after + 120
    assert result.payload.exp > result.payload.iat
    # NBF never precedes IAT.
    assert result.payload.nbf <= result.payload.iat + 1


async def test_mint_resource_dropped_when_absent(token_minter):
    result = token_minter.mint(
        user_id="user-alice",
        agent=_agent(),
        consent=_consent(),
        risk_tier="low",
        scope_list=["schedule.read"],
        ttl_seconds=300,
        max_uses=50,
    )
    claims = JsonWebToken(algorithms=["EdDSA"]).decode(result.jwt, token_minter.keys.jwks())
    # Low-risk read: no action/resource/approval_id claims should be emitted.
    assert "resource" not in claims
    assert "action" not in claims or claims.get("action") is None
    assert "approval_id" not in claims or claims.get("approval_id") is None
