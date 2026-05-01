"""Lifecycle tests for ConsentManager: create, consume (atomic boundaries),
revoke, expiry auto-promotion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from services.auth_server.app.services.consent_manager import (
    ConsentExhausted,
    ConsentManager,
    ConsentNotFound,
)


pytestmark = pytest.mark.asyncio


async def _make(session, *, max_uses=3, ttl=3600, risk="low") -> str:
    m = ConsentManager()
    c = await m.create(
        session,
        user_id="user-alice",
        agent_client_id="agent-1",
        scope=["schedule.read"],
        risk_tier=risk,
        ttl_seconds=ttl,
        max_uses=max_uses,
    )
    return c.consent_id


async def test_create_initial_counters(auth_session):
    cid = await _make(auth_session)
    c = await ConsentManager().get(auth_session, cid)
    assert c.status == "active"
    assert c.current_uses == 0
    assert c.max_uses == 3


async def test_consume_increments_usage(auth_session):
    cid = await _make(auth_session, max_uses=3)
    m = ConsentManager()
    c = await m.consume(auth_session, cid, amount=1)
    assert c.current_uses == 1
    assert c.status == "active"


async def test_consume_marks_exhausted_at_last_use(auth_session):
    cid = await _make(auth_session, max_uses=1)
    m = ConsentManager()
    c = await m.consume(auth_session, cid, amount=1)
    assert c.current_uses == 1
    assert c.status == "exhausted"


async def test_consume_after_exhaustion_raises(auth_session):
    cid = await _make(auth_session, max_uses=1)
    m = ConsentManager()
    await m.consume(auth_session, cid)
    with pytest.raises(ConsentExhausted):
        await m.consume(auth_session, cid)


async def test_consume_over_budget_marks_and_raises(auth_session):
    cid = await _make(auth_session, max_uses=2)
    m = ConsentManager()
    with pytest.raises(ConsentExhausted):
        await m.consume(auth_session, cid, amount=5)
    c = await m.get(auth_session, cid)
    assert c.status == "exhausted"


async def test_consume_expired_marks_and_raises(auth_session):
    cid = await _make(auth_session, ttl=1)
    m = ConsentManager()
    c = await m.get(auth_session, cid)
    c.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await auth_session.commit()

    with pytest.raises(ConsentExhausted):
        await m.consume(auth_session, cid)
    c = await m.get(auth_session, cid)
    assert c.status == "expired"


async def test_revoke_sets_status(auth_session):
    cid = await _make(auth_session)
    m = ConsentManager()
    c = await m.revoke(auth_session, cid)
    assert c.status == "revoked"
    with pytest.raises(ConsentExhausted):
        await m.consume(auth_session, cid)


async def test_get_missing_raises(auth_session):
    m = ConsentManager()
    with pytest.raises(ConsentNotFound):
        await m.get(auth_session, "consent-does-not-exist")
