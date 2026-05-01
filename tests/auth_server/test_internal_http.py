"""HTTP tests for /v1/internal/approvals/{id} — the Gateway step-up binding
contract.
"""

from __future__ import annotations

import pytest

from tests.dpop_helpers import new_private_key, token_exchange_headers


pytestmark = pytest.mark.asyncio
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}

HELPER = {
    "client_id": "agent-course-helper",
    "client_secret": "local-dev-helper-secret",
}

_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


async def _initiate_high_risk(auth_client) -> str:
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            **HELPER,
            "user_hint": "user-alice",
            "scope": "course.add",
            "action": "course.add",
            "resource": {"type": "course", "student_id": "090220101", "course_id": "21513"},
        },
    )
    assert ciba.status_code == 200, ciba.text
    return ciba.json()["auth_req_id"]


async def test_internal_requires_service_token(auth_client):
    auth_req_id = await _initiate_high_risk(auth_client)
    resp = await auth_client.get(f"/v1/internal/approvals/{auth_req_id}")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "service_token_invalid"


async def test_internal_rejects_wrong_service_token(auth_client):
    auth_req_id = await _initiate_high_risk(auth_client)
    resp = await auth_client.get(
        f"/v1/internal/approvals/{auth_req_id}",
        headers={"X-Service-Token": "nope"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "service_token_invalid"


async def test_internal_returns_binding_projection(auth_client):
    auth_req_id = await _initiate_high_risk(auth_client)
    resp = await auth_client.get(
        f"/v1/internal/approvals/{auth_req_id}", headers=_GW_TOKEN
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["auth_req_id"] == auth_req_id
    assert body["status"] == "pending"
    assert body["user_id"] == "user-alice"
    assert body["agent_client_id"] == "agent-course-helper"
    assert body["action"] == "course.add"
    assert body["resource"]["course_id"] == "21513"
    assert body["risk_tier"] == "high"
    assert body["consumed_at"] is None
    assert body["consumed_by_jti"] is None


async def test_internal_reflects_consumed_state(auth_client, mobile_client):
    auth_req_id = await _initiate_high_risk(auth_client)
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    dpop_key = new_private_key()

    tok = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
        headers=token_exchange_headers(str(auth_client.base_url), dpop_key),
    )
    assert tok.status_code == 200, tok.text
    access = tok.json()["access_token"]

    # The introspection response surfaces jti via claims; extracting it
    # here keeps the test independent of the minter's internal fields.
    intro = await auth_client.post("/v1/introspect", data={"token": access}, headers=_GW_TOKEN)
    jti_from_token = intro.json()["claims"]["jti"]

    resp = await auth_client.get(
        f"/v1/internal/approvals/{auth_req_id}", headers=_GW_TOKEN
    )
    body = resp.json()
    assert body["status"] == "approved"
    assert body["consumed_at"] is not None
    assert body["consumed_by_jti"] == jti_from_token


async def test_internal_unknown_approval(auth_client):
    resp = await auth_client.get(
        "/v1/internal/approvals/does-not-exist", headers=_GW_TOKEN
    )
    assert resp.status_code == 404
    assert resp.json()["detail"] == "approval_not_found"
