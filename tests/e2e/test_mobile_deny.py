import pytest

from .helpers import DEFAULT_VIEWER, ciba, exchange, mobile_deny


@pytest.mark.asyncio
async def test_mobile_deny_blocks_token_exchange(auth_client, mobile_client):
    cid, csec = DEFAULT_VIEWER
    arid = await ciba(
        auth_client,
        client_id=cid,
        client_secret=csec,
        user_hint="user-alice",
        scope="schedule.read",
    )
    await mobile_deny(mobile_client, arid)

    resp = await exchange(
        auth_client, client_id=cid, client_secret=csec, auth_req_id=arid
    )
    assert resp.status_code == 400
    assert "access_denied" in resp.text
