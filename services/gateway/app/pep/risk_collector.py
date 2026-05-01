"""Risk-signal collection for the PDP context.

The Gateway is the only component that sees every incoming agent request,
which makes it the natural place to compute rate/velocity signals and to
probe Kepler Twin for environmental facts (e.g. whether the registration
period is currently open). Signals computed here are packaged into the
``context.risk_signals`` block of the AuthZEN decision request so the PDP
can reason about contextual risk without hand-rolling its own stateful
counters.

All counters are process-local; a production deployment would replace
them with Redis / a TTL KV store.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import UTC, datetime
from typing import Any

import httpx

from shared.kepler_common.correlation import propagate_headers

# Sliding-window counter: maps agent_client_id → timestamps of recent requests.
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)

# Velocity thresholds are Gateway-local "early warning" values; they only
# *flag* a signal. Actual deny thresholds live in PDP's velocity_limit rule.
_VELOCITY_WINDOW_SECONDS = 60
_VELOCITY_WARN_THRESHOLD = 10

# Distinct resource fan-out window: same agent touches many different resources
# in a short period. Useful as a soft scraping/probing signal.
_RESOURCE_WINDOW_SECONDS = 300
_RESOURCE_WARN_THRESHOLD = 5
_RESOURCE_BUCKETS: dict[str, deque[tuple[float, str]]] = defaultdict(deque)

# DPoP key observation window. A first-seen proof key on a high-risk action is
# treated as a "new device/key" signal.
_DPOP_JKT_WINDOW_SECONDS = 86400
_known_dpop_jkts: dict[str, float] = {}

# JTI observation window for replay detection. We deliberately do NOT deny
# a repeated JTI at the Gateway: auth_server-issued tokens may legitimately
# be reused while within ``max_uses``. Instead we flag the reuse and let the
# PDP fold the signal into its decision (e.g. require step-up or deny when
# combined with other risk signals). Also see ADR: "replay is a risk
# signal, not a crypto invariant for this PoC".
_JTI_WINDOW_SECONDS = 300
_jti_last_seen: dict[str, float] = {}


def _record_velocity(agent_id: str) -> int:
    now = time.time()
    bucket = _BUCKETS[agent_id]
    while bucket and bucket[0] < now - _VELOCITY_WINDOW_SECONDS:
        bucket.popleft()
    bucket.append(now)
    return len(bucket)


def _record_jti_and_is_replay(jti: str) -> bool:
    """Record the first time we see ``jti`` and return True on subsequent sightings.

    Evicts observations older than _JTI_WINDOW_SECONDS so the table stays
    bounded. Good enough for a single-process PoC; a production deployment
    would back this with Redis or a bloom filter.
    """
    now = time.time()
    stale = [k for k, t in _jti_last_seen.items() if t < now - _JTI_WINDOW_SECONDS]
    for k in stale:
        _jti_last_seen.pop(k, None)
    seen_before = jti in _jti_last_seen
    _jti_last_seen[jti] = now
    return seen_before


def _record_resource_and_is_cross_pattern(agent_id: str, resource_id: str) -> bool:
    now = time.time()
    bucket = _RESOURCE_BUCKETS[agent_id]
    while bucket and bucket[0][0] < now - _RESOURCE_WINDOW_SECONDS:
        bucket.popleft()
    bucket.append((now, resource_id))
    distinct = {rid for _, rid in bucket if rid}
    return len(distinct) > _RESOURCE_WARN_THRESHOLD


def _record_dpop_jkt_and_is_new(jkt: str | None) -> bool:
    if not jkt:
        return False
    now = time.time()
    stale = [key for key, ts in _known_dpop_jkts.items() if ts < now - _DPOP_JKT_WINDOW_SECONDS]
    for key in stale:
        _known_dpop_jkts.pop(key, None)
    seen_before = jkt in _known_dpop_jkts
    _known_dpop_jkts[jkt] = now
    return not seen_before


class RegistrationPeriodCache:
    """Caches the Kepler Twin registration-period status.

    The PDP needs to know whether course add/drop is even allowed right now.
    Polling Kepler on every request would be wasteful, so we cache it with
    a short TTL. If the probe fails, we return ``None`` and the PDP should
    treat the signal as "unknown" rather than permitting.
    """

    def __init__(self, kepler_url: str, service_token: str, ttl_seconds: int = 30):
        self._url = kepler_url.rstrip("/")
        self._service_token = service_token
        self._ttl = ttl_seconds
        self._cached: dict[str, Any] | None = None
        self._fetched_at: float = 0.0

    async def get(self) -> dict[str, Any] | None:
        now = time.time()
        if self._cached is not None and now - self._fetched_at < self._ttl:
            return self._cached
        headers = propagate_headers()
        headers["X-Service-Token"] = self._service_token
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(
                    f"{self._url}/internal/registration-period", headers=headers
                )
            resp.raise_for_status()
            self._cached = resp.json()
            self._fetched_at = now
            return self._cached
        except Exception:
            return None


class RiskCollector:
    def __init__(self, reg_period: RegistrationPeriodCache):
        self._reg_period = reg_period

    async def collect(
        self,
        *,
        agent_client_id: str,
        action_risk_tier: str,
        token_jti: str,
        resource_body: dict[str, Any] | None = None,
        dpop_jkt: str | None = None,
    ) -> dict[str, Any]:
        now_utc = datetime.now(UTC)
        velocity_count = _record_velocity(agent_client_id)
        resource_body = resource_body or {}
        resource_id = str(resource_body.get("course_id") or resource_body.get("student_id") or resource_body.get("type") or "")
        signals: dict[str, Any] = {
            "unusual_hour": now_utc.hour >= 23 or now_utc.hour < 6,
            "high_velocity": velocity_count > _VELOCITY_WARN_THRESHOLD,
            "velocity_count": velocity_count,
            "new_device": _record_dpop_jkt_and_is_new(dpop_jkt),
            # Replay detection: same JTI observed twice in the window. The
            # PDP consumes this as a weighted risk signal — it does NOT cause
            # a Gateway-level deny, because legitimate re-use under max_uses
            # is part of the token contract.
            "replay_suspected": _record_jti_and_is_replay(token_jti),
            "cross_resource_pattern": _record_resource_and_is_cross_pattern(agent_client_id, resource_id),
        }

        # Registration-period probing is only relevant for write actions;
        # skip for low-risk reads to avoid unnecessary network hops.
        if action_risk_tier == "high":
            period = await self._reg_period.get()
            if period is not None:
                signals["registration_period_status"] = period.get("status")
                signals["registration_period_closed"] = period.get("status") != "open"
            else:
                signals["registration_period_status"] = "unknown"

        return signals
