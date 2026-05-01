import pytest

from .helpers import gateway_action, mint_low_risk_token


@pytest.mark.asyncio
async def test_scope_outside_token_is_denied(auth_client, mobile_client, gateway_client):
    token = await mint_low_risk_token(
        auth_client, mobile_client, scope="schedule.read"
    )
    r = await gateway_action(
        gateway_client,
        token=token,
        action="course.search",
        resource={},
    )
    assert r.status_code == 403
    assert "scope.missing:course.search" in r.text
