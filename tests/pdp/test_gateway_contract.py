"""Gateway ↔ PDP contract tests.

These tests stitch two independently-developed components together:

* The Gateway's ``context_enricher.build_decision_request`` — the ONLY
  code path that produces a PDP decision context in production.
* The PDP's ``DecisionRequest`` pydantic model — the strict validator at
  the PDP HTTP boundary.

A test failure here means the Gateway and PDP have drifted apart, and
the thesis claim "the Gateway's decision context always parses at the
PDP" no longer holds. Smoke tests at the HTTP layer might still pass
(because one side would send extra/omit fields pydantic tolerates), but
the contract would be broken, and that is exactly the class of bug
integration tests should catch.

Why we do not run the full HTTP stack here: the in-process harness in
``tests/conftest.py`` requires six services to boot and an external
Kepler Twin. For a contract test we only need the Gateway's enricher
and the PDP's evaluator — both importable cheaply in a unit-test
process. Keeping the test fast (<200 ms) means it runs on every commit.
"""

from __future__ import annotations

import time
from typing import Any
from unittest.mock import MagicMock

import pytest

from services.gateway.app.pep.context_enricher import build_decision_request
from services.pdp.app.domain import DecisionRequest
from services.pdp.app.runtime import evaluator
from shared.kepler_common.action_catalog import load_catalog, default_catalog_path
from shared.kepler_common.jwt_types import AccessTokenPayload, ActClaim, ResourceBinding


_STUDENT_ALICE = "090220101"
_STUDENT_BOB = "090220102"
_CRN_OK = "21631"


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(default_catalog_path())


def _mk_request() -> Any:
    """A FastAPI Request stub that ``build_decision_request`` can read.

    context_enricher only reads ``request.client.host`` and
    ``request.headers.get("user-agent")``, so a MagicMock wired with
    those two attributes is enough.
    """
    req = MagicMock()
    req.client.host = "127.0.0.1"
    req.headers.get.return_value = "pytest-contract"
    return req


def _mk_token(
    *,
    sub: str = "user-alice",
    agent_id: str = "agent-schedule-viewer",
    scope: str = "schedule.read",
    action: str | None = None,
    resource: ResourceBinding | None = None,
    approval_id: str | None = None,
    risk_tier: str = "low",
    max_uses: int = 50,
) -> AccessTokenPayload:
    now = int(time.time())
    return AccessTokenPayload(
        iss="http://auth-test",
        sub=sub,
        act=ActClaim(sub=agent_id, agent_version="0.1.0", agent_model="stub"),
        azp=agent_id,
        aud="kepler-gateway",
        scope=scope,
        consent_id="consent-contract",
        approval_id=approval_id,
        action=action,
        resource=resource,
        risk_tier=risk_tier,  # type: ignore[arg-type]
        max_uses=max_uses,
        jti=f"jti-{now}",
        iat=now,
        nbf=now,
        exp=now + 600,
    )


def _mk_introspection(
    *,
    student_id: str = _STUDENT_ALICE,
    agent_active: bool = True,
    trust_tier: str = "tier1",
    consent_status: str = "active",
    current_uses: int = 0,
    max_uses: int = 10,
) -> dict[str, Any]:
    return {
        "active": True,
        "claims": {},
        "subject_state": {"status": "active", "kepler_student_id": student_id},
        "agent_state": {
            "client_id": "agent-schedule-viewer",
            "is_active": agent_active,
            "trust_tier": trust_tier,
            "risk_tier_cap": "low",
            "version": "0.1.0",
            "model": "stub",
        },
        "consent_state": {
            "consent_id": "consent-contract",
            "status": consent_status,
            "current_uses": current_uses,
            "max_uses": max_uses,
            "expires_at": "2099-01-01T00:00:00Z",
        },
        "reasons": [],
    }


# ---- 1. Strict parse of Gateway output -----------------------------------


def test_gateway_low_risk_context_parses_as_decision_request(catalog):
    spec = catalog.get("schedule.read")
    token = _mk_token()
    intro = _mk_introspection()
    agent_props = {
        "trust_tier": "tier1",
        "is_active": True,
        "risk_tier_cap": "low",
        "version": "0.1.0",
        "model": "stub",
    }
    risk_signals = {
        "unusual_hour": False,
        "high_velocity": False,
        "velocity_count": 1,
        "new_device": False,
        "replay_suspected": False,
    }

    ctx = build_decision_request(
        request=_mk_request(),
        request_id="rid-contract-1",
        action_spec=spec,
        resource_body={"student_id": _STUDENT_ALICE},
        token_payload=token,
        introspection=intro,
        agent_props=agent_props,
        risk_signals=risk_signals,
        step_up_satisfied=False,
    )

    # This is the canary: any Gateway-side drift in ``context`` keys /
    # types will raise ValidationError here. DO NOT "fix" a failure by
    # relaxing the PDP schema — fix the drifting side instead.
    parsed = DecisionRequest.model_validate(ctx)

    assert parsed.subject.id == "user-alice"
    assert parsed.action.name == "schedule.read"
    assert parsed.action.properties["required_scope"] == "schedule.read"
    assert parsed.context.token.jti == token.jti
    assert parsed.context.token.scope == ["schedule.read"]


def test_gateway_high_risk_context_parses_as_decision_request(catalog):
    """A high-risk action with a bound resource also round-trips cleanly."""
    spec = catalog.get("course.add")
    bound = ResourceBinding(
        type="enrollment",
        student_id=_STUDENT_ALICE,
        course_id=_CRN_OK,
    )
    token = _mk_token(
        sub="user-alice",
        agent_id="agent-course-helper",
        scope="course.add",
        action="course.add",
        resource=bound,
        approval_id="ar-contract",
        risk_tier="high",
        max_uses=1,
    )
    intro = _mk_introspection(max_uses=1)
    agent_props = {
        "trust_tier": "tier2",
        "is_active": True,
        "risk_tier_cap": "high",
        "version": "0.1.0",
        "model": "stub",
    }
    risk_signals = {
        "unusual_hour": False,
        "high_velocity": False,
        "velocity_count": 1,
        "replay_suspected": False,
        "registration_period_status": "open",
        "registration_period_closed": False,
    }

    ctx = build_decision_request(
        request=_mk_request(),
        request_id="rid-contract-2",
        action_spec=spec,
        resource_body={"student_id": _STUDENT_ALICE, "course_id": _CRN_OK},
        token_payload=token,
        introspection=intro,
        agent_props=agent_props,
        risk_signals=risk_signals,
        step_up_satisfied=False,
    )
    parsed = DecisionRequest.model_validate(ctx)
    assert parsed.action.properties["risk_tier"] == "high"
    assert parsed.action.properties["requires_action_binding"] is True
    # Resource binding survived the round-trip.
    assert parsed.context.token.resource is not None
    assert parsed.context.token.resource["student_id"] == _STUDENT_ALICE
    assert parsed.context.token.resource["course_id"] == _CRN_OK


# ---- 2. End-to-end decision flows ---------------------------------------


def test_contract_low_risk_permit(catalog):
    """Alice reads her own schedule — all rules pass."""
    spec = catalog.get("schedule.read")
    token = _mk_token()
    intro = _mk_introspection()
    agent_props = {
        "trust_tier": "tier1",
        "is_active": True,
        "risk_tier_cap": "low",
        "version": "0.1.0",
        "model": "stub",
    }
    ctx = build_decision_request(
        request=_mk_request(),
        request_id="rid-permit",
        action_spec=spec,
        resource_body={"student_id": _STUDENT_ALICE},
        token_payload=token,
        introspection=intro,
        agent_props=agent_props,
        risk_signals={
            "unusual_hour": False,
            "high_velocity": False,
            "velocity_count": 1,
            "replay_suspected": False,
        },
        step_up_satisfied=False,
    )
    DecisionRequest.model_validate(ctx)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "permit"
    assert result["policy_name"] == "permit_default"


def test_contract_cross_user_deny(catalog):
    """Even if the Gateway's hardening is bypassed in the context, the
    PDP independently rejects a cross-user resource."""
    spec = catalog.get("schedule.read")
    token = _mk_token()  # token belongs to Alice
    # Note: in production the Gateway's resource hardener would pin the
    # student_id back to Alice BEFORE calling the PDP. This test
    # simulates what the PDP does if the Gateway's hardening ever drops
    # out (defence in depth).
    intro = _mk_introspection(student_id=_STUDENT_ALICE)
    agent_props = {
        "trust_tier": "tier1",
        "is_active": True,
        "risk_tier_cap": "low",
        "version": "0.1.0",
        "model": "stub",
    }
    ctx = build_decision_request(
        request=_mk_request(),
        request_id="rid-cross",
        action_spec=spec,
        resource_body={"student_id": _STUDENT_BOB},  # Alice's token, Bob's data
        token_payload=token,
        introspection=intro,
        agent_props=agent_props,
        risk_signals={
            "unusual_hour": False,
            "high_velocity": False,
            "velocity_count": 1,
            "replay_suspected": False,
        },
        step_up_satisfied=False,
    )
    DecisionRequest.model_validate(ctx)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "resource_ownership"
    assert any("cross_user_access" in r for r in result["reasons"])


def test_contract_high_risk_step_up(catalog):
    """High-risk write + unusual hour → PDP demands a fresh approval."""
    spec = catalog.get("course.add")
    bound = ResourceBinding(
        type="enrollment",
        student_id=_STUDENT_ALICE,
        course_id=_CRN_OK,
    )
    token = _mk_token(
        sub="user-alice",
        agent_id="agent-course-helper",
        scope="course.add",
        action="course.add",
        resource=bound,
        approval_id="ar-contract",
        risk_tier="high",
        max_uses=1,
    )
    intro = _mk_introspection(max_uses=1)
    agent_props = {
        "trust_tier": "tier2",
        "is_active": True,
        "risk_tier_cap": "high",
        "version": "0.1.0",
        "model": "stub",
    }
    ctx = build_decision_request(
        request=_mk_request(),
        request_id="rid-stepup",
        action_spec=spec,
        resource_body={"student_id": _STUDENT_ALICE, "course_id": _CRN_OK},
        token_payload=token,
        introspection=intro,
        agent_props=agent_props,
        risk_signals={
            "unusual_hour": True,  # <-- triggers step-up
            "high_velocity": False,
            "velocity_count": 1,
            "replay_suspected": False,
            "registration_period_status": "open",
        },
        step_up_satisfied=False,
    )
    DecisionRequest.model_validate(ctx)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "step_up"
    assert result["policy_name"] == "step_up_required"
    # Step-up is an intermediate decision — no obligations are emitted
    # (the consent.consume obligation would only run on permit).
    assert result["obligations"] == []
