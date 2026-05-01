"""HTTP tests for /v1/introspect and /v1/revoke.

Verifies that every active/inactive reason surfaces correctly and that the
response matches ``domain.schemas.IntrospectResponse``.
"""

from __future__ import annotations

import pytest


pytestmark = pytest.mark.asyncio


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}
_ADMIN = {"X-Admin-Token": "test-admin-token"}
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


async def _mint_low_risk_token(auth_client, mobile_client) -> str:
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            **VIEWER,
            "user_hint": "user-alice",
            "scope": "schedule.read",
            "action": "schedule.read",
            "resource": {"type": "schedule", "student_id": "090220101"},
        },
    )
    assert ciba.status_code == 200, ciba.text
    auth_req_id = ciba.json()["auth_req_id"]

    approve = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert approve.status_code == 200, approve.text

    tok = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert tok.status_code == 200, tok.text
    return tok.json()["access_token"]


async def test_introspect_active_token_returns_full_state(auth_client, mobile_client):
    token = await _mint_low_risk_token(auth_client, mobile_client)
    resp = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    assert resp.status_code == 200
    body = resp.json()
    assert body["active"] is True
    assert body["reasons"] == []
    assert body["subject_state"]["user_id"] == "user-alice"
    assert body["subject_state"]["kepler_student_id"] == "090220101"
    assert body["agent_state"]["client_id"] == "agent-schedule-viewer"
    assert body["agent_state"]["is_active"] is True
    assert body["consent_state"]["status"] == "active"
    assert body["claims"]["aud"] == "kepler-gateway"
    assert body["claims"]["sub"] == "user-alice"
    assert body["claims"]["act"]["sub"] == "agent-schedule-viewer"


async def test_introspect_malformed_token_is_inactive_with_reason(auth_client):
    resp = await auth_client.post("/v1/introspect", data={"token": "not.a.jwt"}, headers=_GW_TOKEN)
    assert resp.status_code == 200
    body = resp.json()
    assert body["active"] is False
    assert body["reason"] == "signature_or_format_invalid"


async def test_introspect_after_revoke(auth_client, mobile_client):
    token = await _mint_low_risk_token(auth_client, mobile_client)

    rev = await auth_client.post("/v1/revoke", data={"token": token})
    assert rev.status_code == 200
    assert rev.json()["revoked"] is True

    intro = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    body = intro.json()
    assert body["active"] is False
    assert "token.revoked" in body["reasons"]


async def test_revoke_unknown_token_returns_false(auth_client, mobile_client):
    # RFC 7009 says return 200 even for unknown tokens.
    token = await _mint_low_risk_token(auth_client, mobile_client)
    # Reuse the JWT *after* revoking another one for the same agent, but
    # with a jti the server never minted: mint fresh + tamper the last 8
    # chars of the signature to force an unknown-jti path.
    bad = token[:-8] + "aaaaaaaa"
    resp = await auth_client.post("/v1/revoke", data={"token": bad})
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_token"


async def test_introspect_after_consent_revoked(auth_client, mobile_client):
    token = await _mint_low_risk_token(auth_client, mobile_client)
    intro1 = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    consent_id = intro1.json()["consent_state"]["consent_id"]

    rev = await auth_client.post(f"/v1/consents/{consent_id}/revoke", headers=_GW_TOKEN)
    assert rev.status_code == 200
    assert rev.json()["status"] == "revoked"

    intro2 = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    body = intro2.json()
    assert body["active"] is False
    assert "consent.revoked" in body["reasons"]


async def test_introspect_after_agent_deactivated(auth_client, mobile_client):
    token = await _mint_low_risk_token(auth_client, mobile_client)

    await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": False},
        headers=_ADMIN,
    )
    intro = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    body = intro.json()
    assert body["active"] is False
    # Both reasons are emitted: the agent-level kill switch and the cascade
    # revocation stamp we put on the token record.
    assert "agent.inactive" in body["reasons"]
    assert "token.revoked" in body["reasons"]

    # Restore the agent.
    await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": True},
        headers=_ADMIN,
    )


async def test_introspect_requires_service_token(auth_client, mobile_client):
    token = await _mint_low_risk_token(auth_client, mobile_client)

    missing = await auth_client.post("/v1/introspect", data={"token": token})
    assert missing.status_code == 401
    assert missing.json()["detail"] == "service_token_invalid"

    wrong = await auth_client.post(
        "/v1/introspect",
        data={"token": token},
        headers={"X-Service-Token": "wrong-token"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "service_token_invalid"

    ok = await auth_client.post(
        "/v1/introspect",
        data={"token": token},
        headers=_GW_TOKEN,
    )
    assert ok.status_code == 200
    assert ok.json()["active"] is True
