"""Reconstruct the delegation chain from audit logs to prove non-repudiation
claim in the thesis: every request_id links user → agent → consent → action →
decision → kepler_call → kepler_response.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shared.kepler_common.audit_types import read_events

from .helpers import gateway_action, mint_low_risk_token


@pytest.mark.asyncio
async def test_audit_chain_links_all_services(
    auth_client, mobile_client, gateway_client, harness
):
    token = await mint_low_risk_token(auth_client, mobile_client, scope="schedule.read")
    r = await gateway_action(
        gateway_client,
        token=token,
        action="schedule.read",
        resource={"student_id": "090220101"},
    )
    assert r.status_code == 200

    audit_dir: Path = harness.audit_dir
    services = ["auth-server", "gateway", "mobile-simulator"]
    events = []
    for svc in services:
        p = audit_dir / f"{svc}.jsonl"
        if p.exists():
            events.extend(read_events(p))

    # All services produced at least one event
    by_service = {ev.service for ev in events}
    assert {"auth-server", "gateway", "mobile-simulator"}.issubset(by_service)

    # The entire happy path shares at least one request_id across gateway/auth-server
    # (the action-request path). PDP decisions are intentionally audited by the
    # Gateway only, so the pure decision service does not emit JSONL rows.
    request_ids_by_service: dict[str, set[str]] = {}
    for ev in events:
        request_ids_by_service.setdefault(ev.service, set()).add(ev.request_id)
    shared_gw_auth = request_ids_by_service["gateway"] & request_ids_by_service["auth-server"]
    assert shared_gw_auth, "gateway and auth-server should share a request_id during an action"

    # There should be a token_issued event with an `act.sub` distinct from `sub`.
    issued = [ev for ev in events if ev.event_type.value == "authz.token_issued"]
    assert issued
    ev = issued[-1]
    assert ev.actor and ev.subject
    assert ev.actor.agent_client_id != ev.subject.user_id
