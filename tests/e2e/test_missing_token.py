import pytest


@pytest.mark.asyncio
async def test_missing_token_is_401(gateway_client):
    r = await gateway_client.post(
        "/v1/actions/schedule.read",
        json={"resource": {"student_id": "student-alice"}},
    )
    assert r.status_code == 401
