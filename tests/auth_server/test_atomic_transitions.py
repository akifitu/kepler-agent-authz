from __future__ import annotations

import asyncio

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
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


async def _approved_request(auth_client, mobile_client, *, high_risk: bool = False) -> str:
    payload = {
        **(HELPER if high_risk else VIEWER),
        "user_hint": "user-alice",
        "scope": "course.add" if high_risk else "schedule.read",
        "action": "course.add" if high_risk else "schedule.read",
        "resource": {
            "type": "enrollment",
            "student_id": "090220101",
            "course_id": "23604",
        }
        if high_risk
        else {"type": "schedule", "student_id": "090220101"},
    }
    ciba = await auth_client.post("/v1/authz/ciba", json=payload)
    assert ciba.status_code == 200, ciba.text
    auth_req_id = ciba.json()["auth_req_id"]
    approve = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert approve.status_code == 200, approve.text
    return auth_req_id


async def test_parallel_token_exchange_only_mints_once(auth_client, mobile_client):
    auth_req_id = await _approved_request(auth_client, mobile_client)

    async def exchange_once():
        return await auth_client.post(
            "/v1/authz/token",
            json={**VIEWER, "auth_req_id": auth_req_id},
        )

    first, second = await asyncio.gather(exchange_once(), exchange_once())
    statuses = sorted([first.status_code, second.status_code])
    assert statuses == [200, 400]
    failure = first if first.status_code == 400 else second
    assert failure.json()["detail"] == "approval_already_consumed"


async def test_parallel_consent_consume_single_use_only_allows_one(auth_client, mobile_client):
    auth_req_id = await _approved_request(auth_client, mobile_client, high_risk=True)
    dpop_key = new_private_key()
    token = await auth_client.post(
        "/v1/authz/token",
        json={**HELPER, "auth_req_id": auth_req_id},
        headers=token_exchange_headers(str(auth_client.base_url), dpop_key),
    )
    assert token.status_code == 200, token.text
    consent_id = token.json()["consent_id"]

    async def consume_once():
        return await auth_client.post(
            f"/v1/consents/{consent_id}/consume",
            json={"amount": 1},
            headers=_GW_TOKEN,
        )

    first, second = await asyncio.gather(consume_once(), consume_once())
    statuses = sorted([first.status_code, second.status_code])
    assert statuses == [200, 409]
    failure = first if first.status_code == 409 else second
    assert failure.json()["detail"] == "consent_exhausted"
