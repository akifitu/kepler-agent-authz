"""State-machine tests for CIBAOrchestrator.

Exercises: create → pending, approve/deny transitions, idempotent double
decide, expiry auto-promotion, attach_consent, pending listing.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from services.auth_server.app.domain.models import ApprovalRequest
from services.auth_server.app.services.ciba_orchestrator import CIBAOrchestrator


pytestmark = pytest.mark.asyncio


def _orchestrator(ttl: int = 60) -> CIBAOrchestrator:
    return CIBAOrchestrator(approval_ttl_seconds=ttl)


async def test_create_initial_state(auth_session):
    ar = await _orchestrator().create(
        auth_session,
        user_id="user-alice",
        agent_client_id="agent-1",
        scope=["schedule.read"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    assert ar.status == "pending"
    assert ar.auth_req_id
    assert ar.consumed_at is None
    assert ar.consumed_by_jti is None
    # expires_at is in the future
    exp = ar.expires_at if ar.expires_at.tzinfo else ar.expires_at.replace(tzinfo=UTC)
    assert exp > datetime.now(UTC)


async def test_apply_decision_approve(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    ar = await o.apply_decision(auth_session, ar, decision="approve", evidence={"ok": True})
    assert ar.status == "approved"
    assert ar.decided_at is not None
    assert ar.approval_evidence == {"ok": True}


async def test_apply_decision_deny(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    ar = await o.apply_decision(auth_session, ar, decision="deny", evidence={"ok": False})
    assert ar.status == "denied"


async def test_double_decision_is_noop(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    await o.apply_decision(auth_session, ar, decision="approve", evidence={})
    # Attempting to deny after approval must not flip the status
    ar = await o.apply_decision(auth_session, ar, decision="deny", evidence={})
    assert ar.status == "approved"


async def test_mark_expired_if_needed_promotes_pending(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    # Force expiry in the past
    ar.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await auth_session.commit()
    ar = await o.mark_expired_if_needed(auth_session, ar)
    assert ar.status == "expired"


async def test_mark_expired_is_noop_on_non_pending(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    await o.apply_decision(auth_session, ar, decision="approve", evidence={})
    ar.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await auth_session.commit()
    ar = await o.mark_expired_if_needed(auth_session, ar)
    # An already-approved approval never becomes "expired".
    assert ar.status == "approved"


async def test_list_pending_filters_out_expired(auth_session):
    o = _orchestrator()
    ar_live = await o.create(
        auth_session,
        user_id="u-live",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    ar_stale = await o.create(
        auth_session,
        user_id="u-live",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    ar_stale.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await auth_session.commit()

    items = await o.list_pending_for_user(auth_session, "u-live")
    ids = [a.auth_req_id for a in items]
    assert ar_live.auth_req_id in ids
    assert ar_stale.auth_req_id not in ids


async def test_attach_consent_sets_consent_id(auth_session):
    o = _orchestrator()
    ar = await o.create(
        auth_session,
        user_id="u",
        agent_client_id="a",
        scope=["s"],
        action=None,
        resource=None,
        risk_tier="low",
        binding_message=None,
    )
    await o.attach_consent(auth_session, ar, "consent-xyz")
    fresh = await auth_session.get(ApprovalRequest, ar.auth_req_id)
    assert fresh.consent_id == "consent-xyz"
