import pytest

from .helpers import gateway_action, mint_high_risk_token


@pytest.mark.asyncio
async def test_high_risk_single_use(auth_client, mobile_client, gateway_client):
    bundle = await mint_high_risk_token(
        auth_client, mobile_client, student="090220101", course="23604"
    )

    r1 = await gateway_action(
        gateway_client,
        token=bundle.token,
        action="course.add",
        resource={"student_id": "090220101", "course_id": "23604"},
        dpop_private_key=bundle.dpop_private_key,
    )
    assert r1.status_code == 201 or r1.status_code == 200, r1.text

    # Second attempt must fail: single-use consent is exhausted.
    r2 = await gateway_action(
        gateway_client,
        token=bundle.token,
        action="course.add",
        resource={"student_id": "090220101", "course_id": "23604"},
        dpop_private_key=bundle.dpop_private_key,
    )
    assert r2.status_code in (401, 403)
    assert "consent" in r2.text.lower()
