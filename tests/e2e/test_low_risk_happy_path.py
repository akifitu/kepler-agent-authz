from __future__ import annotations

import base64
import json

import pytest

from .helpers import (
    DEFAULT_VIEWER,
    ciba,
    exchange,
    gateway_action,
    mobile_approve,
)


def _jwt_payload(token: str) -> dict:
    body = token.split(".")[1]
    pad = "=" * (-len(body) % 4)
    return json.loads(base64.urlsafe_b64decode(body + pad))


@pytest.mark.asyncio
async def test_low_risk_happy_path(auth_client, mobile_client, gateway_client):
    cid, csec = DEFAULT_VIEWER

    arid = await ciba(
        auth_client,
        client_id=cid,
        client_secret=csec,
        user_hint="user-alice",
        scope="schedule.read",
    )
    await mobile_approve(mobile_client, arid)

    tok_resp = await exchange(auth_client, client_id=cid, client_secret=csec, auth_req_id=arid)
    assert tok_resp.status_code == 200
    token = tok_resp.json()["access_token"]

    claims = _jwt_payload(token)
    assert claims["sub"] == "user-alice"
    assert claims["act"]["sub"] == cid
    assert claims["aud"] == "kepler-gateway"
    assert claims["scope"] == "schedule.read"
    assert claims["risk_tier"] == "low"

    r = await gateway_action(
        gateway_client,
        token=token,
        action="schedule.read",
        resource={"student_id": "090220101"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["action"] == "schedule.read"
    assert data["decision"] == "permit"
    assert data["data"]["student_number"] == "090220101"
    assert isinstance(data["data"]["items"], list)
