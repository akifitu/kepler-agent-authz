"""HTTP-level tests for /v1/authz/ciba and /v1/authz/token.

Every negative case asserts on the exact error code string (not the HTTP
status alone) because the Gateway and mobile simulator switch on the code
to differentiate e.g. ``authorization_pending`` from ``access_denied``.
"""

from __future__ import annotations

import pytest

from tests.dpop_helpers import new_private_key, token_exchange_headers


pytestmark = pytest.mark.asyncio


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}
HELPER = {
    "client_id": "agent-course-helper",
    "client_secret": "local-dev-helper-secret",
}


async def _initiate(auth_client, **overrides) -> dict:
    body = {
        **VIEWER,
        "user_hint": "user-alice",
        "scope": "schedule.read",
        "action": "schedule.read",
        "resource": {"type": "schedule", "student_id": "090220101"},
    }
    body.update(overrides)
    resp = await auth_client.post("/v1/authz/ciba", json=body)
    return resp


async def test_ciba_returns_auth_req_id_for_valid_request(auth_client):
    resp = await _initiate(auth_client)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["auth_req_id"]
    assert body["expires_in"] > 0


async def test_ciba_invalid_client_secret_is_401(auth_client):
    resp = await _initiate(
        auth_client, **{"client_secret": "wrong"}
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "invalid_client"


async def test_ciba_unknown_client_id_is_401(auth_client):
    resp = await _initiate(auth_client, **{"client_id": "agent-does-not-exist"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "invalid_client"


async def test_ciba_unknown_user_is_400(auth_client):
    resp = await _initiate(auth_client, user_hint="nobody@uni.edu")
    assert resp.status_code == 400
    assert resp.json()["detail"] == "unknown_user"


async def test_ciba_empty_scope_is_400(auth_client):
    resp = await _initiate(auth_client, scope="   ")
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_scope"


async def test_ciba_scope_not_in_allowed_is_400(auth_client):
    # Viewer doesn't have course.add in allowed_scopes.
    resp = await _initiate(
        auth_client,
        scope="course.add",
        action=None,
        resource=None,
    )
    assert resp.status_code == 400
    assert resp.json()["detail"].startswith("scope_not_allowed:")


async def test_ciba_unknown_action_is_400(auth_client):
    resp = await _initiate(auth_client, action="totally.made.up")
    assert resp.status_code == 400
    assert resp.json()["detail"].startswith("unknown_action:")


async def test_ciba_high_risk_missing_resource_is_400(auth_client):
    resp = await _initiate(
        auth_client,
        **{
            **HELPER,
            "scope": "course.add",
            "action": "course.add",
            "resource": None,
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "resource_required_for_high_risk"


async def test_ciba_low_risk_agent_cannot_request_high_risk_action(auth_client):
    # Viewer is low-risk-capped; helper is the high-risk-capable agent.
    # Granting course.add to the viewer must be refused before state mutation.
    # NOTE: the viewer doesn't have course.add in allowed_scopes either, so
    # we test the higher-priority scope guard here.
    resp = await _initiate(
        auth_client,
        scope="course.add",
        action="course.add",
        resource={"type": "course", "student_id": "090220101", "course_id": "21460"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"].startswith("scope_not_allowed:")


async def test_token_exchange_for_unknown_auth_req_id_is_400(auth_client):
    resp = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": "does-not-exist"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_grant"


async def test_token_exchange_pending_is_400(auth_client):
    # Fresh CIBA, not approved yet.
    ciba = await _initiate(auth_client)
    auth_req_id = ciba.json()["auth_req_id"]
    resp = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "authorization_pending"


async def test_token_exchange_wrong_client_is_400(auth_client, mobile_client):
    ciba = await _initiate(auth_client)
    auth_req_id = ciba.json()["auth_req_id"]
    approve = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert approve.status_code == 200

    # Helper presenting its own valid credentials but for a grant it never
    # initiated — must be rejected with invalid_grant, not invalid_client.
    resp = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_grant"


async def test_token_exchange_twice_is_rejected(auth_client, mobile_client):
    ciba = await _initiate(auth_client)
    auth_req_id = ciba.json()["auth_req_id"]
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")

    first = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert first.status_code == 200, first.text

    second = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert second.status_code == 400
    assert second.json()["detail"] == "approval_already_consumed"


async def test_token_exchange_denied_approval_is_access_denied(auth_client, mobile_client):
    ciba = await _initiate(auth_client)
    auth_req_id = ciba.json()["auth_req_id"]
    await mobile_client.post(f"/approvals/{auth_req_id}/deny")

    resp = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "access_denied"


async def test_token_exchange_happy_path_mints_jwt(auth_client, mobile_client):
    ciba = await _initiate(auth_client)
    auth_req_id = ciba.json()["auth_req_id"]
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")

    resp = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # Bearer JWT with three dot-segments.
    assert body["access_token"].count(".") == 2
    assert body["token_type"] == "Bearer"
    assert body["risk_tier"] == "low"
    assert body["consent_id"]
    assert body["expires_in"] > 0


async def test_high_risk_token_exchange_requires_dpop(auth_client, mobile_client):
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            **HELPER,
            "user_hint": "user-alice",
            "scope": "course.add",
            "action": "course.add",
            "resource": {"type": "enrollment", "student_id": "090220101", "course_id": "23604"},
        },
    )
    assert ciba.status_code == 200, ciba.text
    auth_req_id = ciba.json()["auth_req_id"]
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")

    missing = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
    )
    assert missing.status_code == 401
    assert missing.json()["detail"] == "dpop.required"

    wrong = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
        headers={"DPoP": "not-a-jwt"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "dpop.malformed"

    ok = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
        headers=token_exchange_headers(str(auth_client.base_url), new_private_key()),
    )
    assert ok.status_code == 200, ok.text
