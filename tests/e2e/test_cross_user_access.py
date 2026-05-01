import pytest

from .helpers import gateway_action, mint_low_risk_token


@pytest.mark.asyncio
async def test_cross_user_access_denied(auth_client, mobile_client, gateway_client):
    token = await mint_low_risk_token(auth_client, mobile_client, scope="schedule.read")
    r = await gateway_action(
        gateway_client,
        token=token,
        action="schedule.read",
        resource={"student_id": "student-bob"},
    )
    assert r.status_code == 403
    assert "resource.cross_user_access" in r.text
