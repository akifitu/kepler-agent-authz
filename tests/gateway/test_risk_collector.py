from __future__ import annotations

import pytest

from services.gateway.app.pep import risk_collector as rc


class _DummyRegPeriod:
    async def get(self):
        return {"status": "open"}


@pytest.mark.asyncio
async def test_new_device_signal_first_seen_then_false():
    rc._known_dpop_jkts.clear()
    collector = rc.RiskCollector(_DummyRegPeriod())

    first = await collector.collect(
        agent_client_id="agent-1",
        action_risk_tier="high",
        token_jti="jti-1",
        resource_body={"student_id": "090220101", "course_id": "23604"},
        dpop_jkt="jkt-1",
    )
    second = await collector.collect(
        agent_client_id="agent-1",
        action_risk_tier="high",
        token_jti="jti-2",
        resource_body={"student_id": "090220101", "course_id": "23604"},
        dpop_jkt="jkt-1",
    )

    assert first["new_device"] is True
    assert second["new_device"] is False


@pytest.mark.asyncio
async def test_cross_resource_pattern_flags_many_distinct_targets():
    rc._RESOURCE_BUCKETS.clear()
    collector = rc.RiskCollector(_DummyRegPeriod())

    flagged = False
    for i in range(7):
        signals = await collector.collect(
            agent_client_id="agent-2",
            action_risk_tier="low",
            token_jti=f"jti-{i}",
            resource_body={"course_id": f"course-{i}"},
        )
        flagged = signals["cross_resource_pattern"]

    assert flagged is True
