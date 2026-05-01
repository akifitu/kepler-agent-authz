"""Evaluator orchestration tests.

Unit tests in ``test_rules.py`` guarantee each rule behaves correctly in
isolation. These tests verify the evaluator composes rules correctly:
deny short-circuits, step-up downgrades permit but not deny, the
``policy_name`` field attributes the decision to the right rule, and
obligations only appear on a final permit.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from services.pdp.app.domain import DecisionRequest, DecisionResult
from services.pdp.app.engine.evaluator import Evaluator
from services.pdp.app.runtime import evaluator as runtime_evaluator


def _clone(ctx: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(ctx)


# ---- happy path ----------------------------------------------------------


def test_permit_is_default_when_all_rules_pass(valid_context):
    result = runtime_evaluator.evaluate(valid_context)
    assert result["decision"] == "permit"
    assert result["policy_name"] == "permit_default"
    assert result["reason"]
    # Consent obligation is the only obligation expected on a low-risk read.
    assert any(o["id"] == "consent.consume" for o in result["obligations"])


def test_response_matches_pydantic_schema(valid_context):
    """The evaluator output must be serialisable as DecisionResult.

    This catches drift where we add a field that fastapi's response_model
    would strip silently. If this test fails, either update the schema or
    fix the evaluator.
    """
    result = runtime_evaluator.evaluate(valid_context)
    # Should not raise.
    parsed = DecisionResult.model_validate(result)
    assert parsed.decision == "permit"


# ---- deny short-circuits --------------------------------------------------


def test_deny_short_circuits_and_reports_policy_name(valid_context):
    ctx = _clone(valid_context)
    ctx["context"]["token"]["scope"] = ["student.info"]
    result = runtime_evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    # scope_match is order=10; it is the first rule that can fail.
    assert result["policy_name"] == "scope_match"
    assert result["obligations"] == []
    assert result["metadata"]["terminated_by"] == "scope_match"


def test_deny_takes_precedence_over_step_up(valid_context):
    """A deny-qualifying rule downstream of a step-up rule still wins."""
    ctx = _clone(valid_context)
    # Make the request high-risk + contextually risky (triggers step-up)…
    ctx["action"]["name"] = "course.add"
    ctx["action"]["properties"] = {
        "risk_tier": "high",
        "required_scope": "course.add",
        "min_trust_tier": "tier2",
        "requires_action_binding": True,
    }
    ctx["actor"]["properties"]["trust_tier"] = "tier2"
    ctx["resource"] = {
        "type": "enrollment",
        "id": "enrollment:090220101:21631",
        "properties": {"student_id": "090220101", "course_id": "21631"},
    }
    ctx["context"]["token"]["scope"] = ["course.add"]
    ctx["context"]["token"]["action"] = "course.add"
    ctx["context"]["token"]["resource"] = {
        "type": "enrollment",
        "student_id": "090220101",
        "course_id": "21631",
    }
    ctx["context"]["token"]["risk_tier"] = "high"
    ctx["context"]["risk_signals"]["unusual_hour"] = True
    ctx["context"]["risk_signals"]["registration_period_status"] = "closed"
    result = runtime_evaluator.evaluate(ctx)
    # registration_window is order=92, step_up is order=95, so even though
    # step-up would fire, the hard deny in registration_window runs first
    # and short-circuits the whole evaluation.
    assert result["decision"] == "deny"
    assert result["policy_name"] == "registration_window"


# ---- step_up semantics ---------------------------------------------------


def test_step_up_downgrades_final_decision(valid_context):
    ctx = _clone(valid_context)
    ctx["action"]["name"] = "course.add"
    ctx["action"]["properties"] = {
        "risk_tier": "high",
        "required_scope": "course.add",
        "min_trust_tier": "tier2",
        "requires_action_binding": True,
    }
    ctx["actor"]["properties"]["trust_tier"] = "tier2"
    ctx["resource"] = {
        "type": "enrollment",
        "id": "enrollment:090220101:21631",
        "properties": {"student_id": "090220101", "course_id": "21631"},
    }
    ctx["context"]["token"]["scope"] = ["course.add"]
    ctx["context"]["token"]["action"] = "course.add"
    ctx["context"]["token"]["resource"] = {
        "type": "enrollment",
        "student_id": "090220101",
        "course_id": "21631",
    }
    ctx["context"]["token"]["risk_tier"] = "high"
    ctx["context"]["token"]["max_uses"] = 1
    ctx["context"]["consent_state"]["max_uses"] = 1
    ctx["context"]["risk_signals"]["unusual_hour"] = True
    ctx["context"]["risk_signals"]["registration_period_status"] = "open"

    result = runtime_evaluator.evaluate(ctx)
    assert result["decision"] == "step_up"
    assert result["policy_name"] == "step_up_required"
    # Step-up never emits obligations even if other rules would have.
    assert result["obligations"] == []
    # Reason must be human-readable and mention the triggering signal.
    assert "onay" in result["reason"].lower()


# ---- determinism ---------------------------------------------------------


def test_evaluator_is_deterministic(valid_context):
    a = runtime_evaluator.evaluate(_clone(valid_context))
    b = runtime_evaluator.evaluate(_clone(valid_context))
    # Elapsed_ms varies; compare everything else.
    for r in (a, b):
        r["metadata"].pop("elapsed_ms", None)
    assert a == b


# ---- schema acceptance ---------------------------------------------------


def test_decision_request_accepts_valid_context(valid_context):
    DecisionRequest.model_validate(valid_context)


def test_decision_request_rejects_missing_subject(valid_context):
    ctx = _clone(valid_context)
    ctx.pop("subject")
    with pytest.raises(Exception):
        DecisionRequest.model_validate(ctx)
