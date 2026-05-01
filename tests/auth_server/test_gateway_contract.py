"""Gateway ↔ Auth Server introspection contract test.

This test is the single source of truth that the JSON shape returned by
``POST /v1/introspect`` satisfies **both**:

1. The Auth Server's own Pydantic contract (``IntrospectResponse``) —
   guaranteed by FastAPI's response_model serialisation.
2. The exact field paths the Gateway's PEP layer reads at runtime, namely
   every path that survives the ``.get(...) or {}`` defensive idioms in
   ``services/gateway/app/api/actions.py`` and
   ``services/gateway/app/pep/context_enricher.py``.

If any Auth Server change renames, removes, or re-nests a field the
Gateway depends on, this test must fail *before* the change ships. Think
of it as the inverse of ``tests/pdp/test_gateway_contract.py``: that one
locks in the Gateway→PDP request shape; this one locks in the
Auth Server→Gateway introspection response shape.

Covered paths (every one the Gateway actually reads):

* ``active`` (bool)
* ``reasons`` (list[str])
* ``subject_state.status`` (str)
* ``subject_state.kepler_student_id`` (str)
* ``agent_state.trust_tier`` (str)
* ``agent_state.is_active`` (bool)
* ``agent_state.risk_tier_cap`` (str)
* ``agent_state.version`` (str|None — falls back to JWT ``act.agent_version``)
* ``agent_state.model`` (str|None — falls back to JWT ``act.agent_model``)
* ``consent_state`` (entire dict, forwarded verbatim to the PDP)
"""

from __future__ import annotations

import pytest

from services.auth_server.app.domain.schemas import IntrospectResponse


pytestmark = pytest.mark.asyncio
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}
_ADMIN = {"X-Admin-Token": "test-admin-token"}


async def _mint_low_risk_token(auth_client, mobile_client) -> str:
    ciba = await auth_client.post(
        "/v1/authz/ciba",
        json={
            **VIEWER,
            "user_hint": "user-alice",
            "scope": "schedule.read",
            "action": "schedule.read",
            "resource": {"type": "schedule", "student_id": "090220101"},
        },
    )
    assert ciba.status_code == 200, ciba.text
    auth_req_id = ciba.json()["auth_req_id"]
    approve = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert approve.status_code == 200, approve.text
    tok = await auth_client.post(
        "/v1/authz/token",
        json={**VIEWER, "auth_req_id": auth_req_id},
    )
    assert tok.status_code == 200, tok.text
    return tok.json()["access_token"]


async def test_auth_server_response_satisfies_declared_pydantic_contract(
    auth_client, mobile_client
):
    """Sanity gate: the raw JSON Auth Server emits must round-trip
    through the ``IntrospectResponse`` model without ``extra`` fields
    (model_config sets ``extra='forbid'``). If a new field creeps into
    the response dict without being added to the schema, this fails."""
    token = await _mint_low_risk_token(auth_client, mobile_client)
    resp = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    assert resp.status_code == 200

    # Strict validation — extra fields raise.
    parsed = IntrospectResponse.model_validate(resp.json())
    assert parsed.active is True
    assert parsed.reasons == []
    assert parsed.subject_state is not None
    assert parsed.agent_state is not None
    assert parsed.consent_state is not None
    assert parsed.claims is not None


async def test_gateway_introspection_client_sees_every_expected_field(
    harness, auth_client, mobile_client
):
    """The real Gateway ``IntrospectionClient`` (not a mock), pointed at
    the in-process Auth Server via the harness transport, must receive a
    dict containing every path the Gateway PEP layer dereferences. This
    is the end-to-end contract assertion."""
    token = await _mint_low_risk_token(auth_client, mobile_client)

    # Extract the JTI so we can exercise the cache-keyed path.
    intro_raw = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    jti = intro_raw.json()["claims"]["jti"]

    from services.gateway.app.pep.introspection_client import IntrospectionClient

    client = IntrospectionClient("http://auth-test", service_token="test-gw-svc-token", cache_ttl=0)
    data = await client.introspect(token, jti)

    # Top-level fields read from actions.py::check_token.
    assert data["active"] is True
    assert isinstance(data["reasons"], list)

    # Subject state — context_enricher.py + actions.py both read this.
    subject_state = data["subject_state"]
    assert isinstance(subject_state, dict), "subject_state must be a dict, not None"
    assert subject_state["user_id"] == "user-alice"
    assert subject_state["status"] == "active"
    assert subject_state["kepler_student_id"] == "090220101"

    # Agent state — every key actions.py::_agent_props reads.
    agent_state = data["agent_state"]
    assert isinstance(agent_state, dict)
    for required in ("client_id", "is_active", "trust_tier", "risk_tier_cap"):
        assert required in agent_state, f"Gateway relies on agent_state.{required}"
    assert agent_state["is_active"] is True
    assert agent_state["trust_tier"] in {"tier1", "tier2", "tier3"}
    assert agent_state["risk_tier_cap"] in {"low", "high"}
    # version and model may be None; Gateway falls back to JWT act claims.
    assert "version" in agent_state
    assert "model" in agent_state

    # Consent state — the entire dict is forwarded to the PDP.
    consent_state = data["consent_state"]
    assert isinstance(consent_state, dict)
    for required in ("consent_id", "status", "current_uses", "max_uses", "expires_at"):
        assert required in consent_state, f"PDP relies on consent_state.{required}"
    assert consent_state["status"] == "active"
    assert consent_state["current_uses"] == 0

    # The response must still pass Pydantic validation when exercised via
    # the Gateway path — i.e. no in-flight mutation sneaks in.
    parsed = IntrospectResponse.model_validate(data)
    assert parsed.active is True


async def test_inactive_response_still_fits_contract(auth_client):
    """A failing introspection is the common case (revoked, expired, bad
    signature, unknown jti) and the Gateway's ``check_token`` relies on
    ``active`` and ``reasons`` being present *without* subject/agent/consent
    state. Make sure the shape holds in that branch too."""
    resp = await auth_client.post("/v1/introspect", data={"token": "bogus.token.value"}, headers=_GW_TOKEN)
    assert resp.status_code == 200
    data = resp.json()

    # Strict parse must succeed — this is the branch where subject/agent/
    # consent state are legitimately absent.
    parsed = IntrospectResponse.model_validate(data)
    assert parsed.active is False
    assert parsed.reason == "signature_or_format_invalid"
    assert parsed.subject_state is None
    assert parsed.agent_state is None
    assert parsed.consent_state is None

    # And the defensive Gateway idiom ``.get("subject_state") or {}``
    # produces an empty dict on this response, so downstream code doesn't
    # need try/except. Document that guarantee explicitly.
    assert (data.get("subject_state") or {}) == {}
    assert (data.get("agent_state") or {}) == {}
    assert (data.get("consent_state") or {}) == {}


async def test_agent_deactivation_surfaces_in_gateway_introspection_view(
    harness, auth_client, mobile_client
):
    """Ensures the ``agent.inactive`` reason code the Gateway switches on
    travels end-to-end through the real ``IntrospectionClient`` path. This
    is the runtime representation of the kill switch."""
    token = await _mint_low_risk_token(auth_client, mobile_client)
    intro_raw = await auth_client.post("/v1/introspect", data={"token": token}, headers=_GW_TOKEN)
    jti = intro_raw.json()["claims"]["jti"]

    # Deactivate the agent — this cascades revoked_at onto all tokens.
    patch = await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": False},
        headers=_ADMIN,
    )
    assert patch.status_code == 200
    assert patch.json()["cascade_revoked"] >= 1

    from services.gateway.app.pep.introspection_client import IntrospectionClient

    client = IntrospectionClient("http://auth-test", service_token="test-gw-svc-token", cache_ttl=0)
    data = await client.introspect(token, jti, bypass_cache=True)
    assert data["active"] is False
    assert "agent.inactive" in data["reasons"]
    assert "token.revoked" in data["reasons"]

    # Restore for subsequent tests.
    await auth_client.patch(
        "/v1/agents/agent-schedule-viewer",
        json={"is_active": True},
        headers=_ADMIN,
    )
