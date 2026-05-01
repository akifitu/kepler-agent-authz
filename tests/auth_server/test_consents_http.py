"""HTTP tests for /v1/consents."""

from __future__ import annotations

import pytest


pytestmark = pytest.mark.asyncio


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


async def _mint(auth_client, mobile_client) -> tuple[str, str]:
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
    auth_req_id = ciba.json()["auth_req_id"]
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    tok = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    token = tok.json()["access_token"]
    intro = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    return token, intro.json()["consent_state"]["consent_id"]


async def test_get_consent_returns_full_view(auth_client, mobile_client):
    _, consent_id = await _mint(auth_client, mobile_client)
    resp = await auth_client.get(f"/v1/consents/{consent_id}", headers=_GW_TOKEN)
    assert resp.status_code == 200
    body = resp.json()
    assert body["consent_id"] == consent_id
    assert body["user_id"] == "user-alice"
    assert body["agent_client_id"] == "agent-schedule-viewer"
    assert body["status"] == "active"
    assert body["max_uses"] >= 1
    assert body["current_uses"] == 0


async def test_get_consent_not_found(auth_client):
    resp = await auth_client.get("/v1/consents/consent-does-not-exist", headers=_GW_TOKEN)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "consent_not_found"


async def test_consume_increments_and_exhausts(auth_client, mobile_client):
    _, consent_id = await _mint(auth_client, mobile_client)
    max_uses = (await auth_client.get(f"/v1/consents/{consent_id}", headers=_GW_TOKEN)).json()["max_uses"]

    # Consume max_uses - 1 times, expect status=active throughout.
    for _ in range(max_uses - 1):
        r = await auth_client.post(f"/v1/consents/{consent_id}/consume", json={}, headers=_GW_TOKEN)
        assert r.status_code == 200
        assert r.json()["status"] == "active"

    final = await auth_client.post(f"/v1/consents/{consent_id}/consume", json={}, headers=_GW_TOKEN)
    assert final.status_code == 200
    assert final.json()["status"] == "exhausted"

    extra = await auth_client.post(f"/v1/consents/{consent_id}/consume", json={}, headers=_GW_TOKEN)
    assert extra.status_code == 409
    assert extra.json()["detail"] == "consent_exhausted"


async def test_consume_unknown_consent(auth_client):
    resp = await auth_client.post("/v1/consents/consent-does-not-exist/consume", json={}, headers=_GW_TOKEN)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "consent_not_found"


async def test_revoke_flips_status(auth_client, mobile_client):
    _, consent_id = await _mint(auth_client, mobile_client)
    r = await auth_client.post(f"/v1/consents/{consent_id}/revoke", headers=_GW_TOKEN)
    assert r.status_code == 200
    assert r.json()["status"] == "revoked"

    # After revoke, further consume is rejected.
    r2 = await auth_client.post(f"/v1/consents/{consent_id}/consume", json={}, headers=_GW_TOKEN)
    assert r2.status_code == 409


async def test_revoke_unknown_consent(auth_client):
    resp = await auth_client.post("/v1/consents/consent-does-not-exist/revoke", headers=_GW_TOKEN)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "consent_not_found"
