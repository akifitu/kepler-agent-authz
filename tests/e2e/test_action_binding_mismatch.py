import pytest

from .helpers import gateway_action, mint_high_risk_token


@pytest.mark.asyncio
async def test_action_binding_resource_mismatch(auth_client, mobile_client, gateway_client):
    # token bound to CS401
    bundle = await mint_high_risk_token(
        auth_client, mobile_client, student="090220101", course="23604"
    )
    # trying to enroll into CS305 instead
    r = await gateway_action(
        gateway_client,
        token=bundle.token,
        action="course.add",
        resource={"student_id": "090220101", "course_id": "23603"},
        dpop_private_key=bundle.dpop_private_key,
    )
    assert r.status_code == 403
    assert "token.resource_mismatch:course_id" in r.text
