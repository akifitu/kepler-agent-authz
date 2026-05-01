"""HTTP-level tests for the admin/registry surface.

Covers:
* ``X-Admin-Token`` guard on every admin endpoint
* ``POST /v1/agents`` bcrypt hash path (returned secret is usable)
* ``PATCH /v1/agents/{id}`` cascade-revokes outstanding tokens when the
  agent is deactivated
"""

from __future__ import annotations

import pytest


pytestmark = pytest.mark.asyncio
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


_ADMIN = {"X-Admin-Token": "test-admin-token"}


async def test_admin_endpoints_require_admin_token(auth_client):
    # POST /v1/users without header
    r = await auth_client.post("/v1/users", json={"email": "noauth@uni.edu"})
    assert r.status_code == 401
    assert r.json()["detail"] == "admin_token_invalid"

    # POST /v1/agents without header
    r = await auth_client.post("/v1/agents", json={"client_name": "NoAuth"})
    assert r.status_code == 401

    # PATCH /v1/agents/{id} without header
    r = await auth_client.patch(
        "/v1/agents/agent-schedule-viewer", json={"is_active": False}
    )
    assert r.status_code == 401


async def test_admin_endpoints_reject_wrong_token(auth_client):
    r = await auth_client.post(
        "/v1/users",
        json={"email": "x@uni.edu"},
        headers={"X-Admin-Token": "wrong-secret"},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == "admin_token_invalid"


async def test_create_user_and_get(auth_client):
    r = await auth_client.post(
        "/v1/users",
        json={"email": "dave@uni.edu", "kepler_student_id": "090220199"},
        headers=_ADMIN,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "dave@uni.edu"
    uid = body["user_id"]

    got = await auth_client.get(f"/v1/users/{uid}", headers=_ADMIN)
    assert got.status_code == 200
    assert got.json()["email"] == "dave@uni.edu"


async def test_register_agent_returns_usable_secret(auth_client):
    r = await auth_client.post(
        "/v1/agents",
        json={
            "client_name": "Probe Agent",
            "allowed_scopes": ["schedule.read"],
            "risk_tier_cap": "low",
            "trust_tier": "tier1",
        },
        headers=_ADMIN,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["client_id"].startswith("agent-")
    secret = body["client_secret"]
    assert secret and len(secret) >= 32

    # The returned secret must be accepted by /v1/authz/ciba (proves bcrypt
    # verify_client_secret round-trips). We use a bogus scope to short-circuit
    # before push; the 400 response still proves authentication succeeded.
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            "client_id": body["client_id"],
            "client_secret": secret,
            "user_hint": "user-alice",
            "scope": "schedule.read",
        },
    )
    # Authenticated but may fail because the webhook push is unreachable in
    # some environments — any non-401 means the bcrypt verify succeeded.
    assert ciba.status_code != 401, ciba.text


async def test_deactivating_agent_cascade_revokes_outstanding_tokens(
    auth_client, mobile_client, harness
):
    # 1. Low-risk CIBA + approval + token so we have a live TokenRecord.
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            "client_id": "agent-schedule-viewer",
            "client_secret": "local-dev-viewer-secret",
            "user_hint": "user-alice",
            "scope": "schedule.read",
            "action": "schedule.read",
            "resource": {"type": "schedule", "student_id": "090220101"},
        },
    )
    assert ciba.status_code == 200, ciba.text
    auth_req_id = ciba.json()["auth_req_id"]

    # Approve it through the mobile simulator (signs with the device key).
    approve = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert approve.status_code == 200, approve.text

    token_resp = await auth_client.post(
        "/v1/authz/token",
        json={
            "client_id": "agent-schedule-viewer",
            "client_secret": "local-dev-viewer-secret",
            "auth_req_id": auth_req_id,
        },
    )
    assert token_resp.status_code == 200, token_resp.text
    access = token_resp.json()["access_token"]

    # 2. Deactivate the agent — cascade_revoked must count at least this one.
    patch = await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": False},
        headers=_ADMIN,
    )
    assert patch.status_code == 200, patch.text
    assert patch.json()["cascade_revoked"] >= 1

    # 3. Introspection should now report inactive with the revocation reason.
    intro = await auth_client.post("/v1/introspect", data={"token": access}, headers=_GW_TOKEN)
    body = intro.json()
    assert body["active"] is False
    reasons = body["reasons"]
    assert "agent.inactive" in reasons
    assert "token.revoked" in reasons

    # Re-activate so subsequent tests are not affected.
    await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": True},
        headers=_ADMIN,
    )


async def test_deactivating_already_inactive_agent_is_idempotent(auth_client):
    # First call
    r1 = await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": False},
        headers=_ADMIN,
    )
    assert r1.status_code == 200
    first = r1.json()["cascade_revoked"]

    # Second call — cascade count must be 0 because the first run already
    # stamped revoked_at on every live token.
    r2 = await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": False},
        headers=_ADMIN,
    )
    assert r2.status_code == 200
    second = r2.json()["cascade_revoked"]
    assert second == 0, f"double-deactivate must not double-revoke: first={first} second={second}"

    # Restore
    await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": True},
        headers=_ADMIN,
    )
