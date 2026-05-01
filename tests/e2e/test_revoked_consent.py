import pytest

from .helpers import gateway_action, mint_low_risk_token


_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


@pytest.mark.asyncio
async def test_revoked_consent_blocks_future_calls(auth_client, mobile_client, gateway_client):
    token = await mint_low_risk_token(auth_client, mobile_client, scope="schedule.read")

    # prove the happy call first
    r1 = await gateway_action(
        gateway_client,
        token=token,
        action="schedule.read",
        resource={"student_id": "090220101"},
    )
    assert r1.status_code == 200

    # decode to get consent_id
    import base64
    import json
    claims_b = token.split(".")[1]
    pad = "=" * (-len(claims_b) % 4)
    claims = json.loads(base64.urlsafe_b64decode(claims_b + pad))
    consent_id = claims["consent_id"]

    rev = await auth_client.post(f"/v1/consents/{consent_id}/revoke", headers=_GW_TOKEN)
    assert rev.status_code == 200

    r2 = await gateway_action(
        gateway_client,
        token=token,
        action="schedule.read",
        resource={"student_id": "090220101"},
    )
    assert r2.status_code == 401
    assert "consent.revoked" in r2.text
