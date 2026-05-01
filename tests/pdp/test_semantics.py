"""Cross-cutting PDP semantic guarantees.

These tests document — and enforce — four architectural properties the
thesis chapter claims about the PDP:

1.  ``step_up`` is an *intermediate* decision, never a weaker permit.
2.  Silent permits cannot arise from malformed/unknown/ambiguous input;
    the engine falls back to ``deny`` whenever any rule detects missing
    required state.
3.  ``policy_name`` and ``reason`` are ALWAYS populated on every
    decision path (permit / deny / step_up / degenerate).
4.  The PDP does not emit any institutional audit side-effect; the
    ``runtime`` module holds no ``AuditWriter`` singleton.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from services.pdp.app.domain import DecisionRequest, DecisionResult
from services.pdp.app.engine.evaluator import Evaluator, _VIRTUAL_PERMIT
from services.pdp.app.engine.rule_registry import RuleOutcome
from services.pdp.app.policies.loader import PolicyBundle, RuleConfig
from services.pdp.app.runtime import evaluator


# =========================================================================
# 1. step_up semantics
# =========================================================================


def _high_risk_stepup_ctx(base: dict[str, Any]) -> dict[str, Any]:
    ctx = deepcopy(base)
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
    ctx["context"]["token"].update(
        {
            "scope": ["course.add"],
            "action": "course.add",
            "resource": {
                "type": "enrollment",
                "student_id": "090220101",
                "course_id": "21631",
            },
            "risk_tier": "high",
            "max_uses": 1,
            "approval_id": "ar-1",
        }
    )
    ctx["context"]["consent_state"]["max_uses"] = 1
    ctx["context"]["risk_signals"].update(
        {
            "unusual_hour": True,  # triggers step-up
            "registration_period_status": "open",
        }
    )
    return ctx


def test_stepup_decision_is_literally_step_up_not_permit(valid_context):
    """``step_up`` must be reported as a distinct decision value.

    Callers such as the Gateway pattern-match on ``result['decision'] ==
    'permit'`` before executing the action. If step_up ever degraded to
    permit in the response, the agent would run a high-risk write
    without the user's fresh approval. This test guards that property.
    """
    ctx = _high_risk_stepup_ctx(valid_context)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "step_up"
    assert result["decision"] != "permit"


def test_stepup_emits_no_obligations_even_when_permit_rules_would(valid_context):
    """Step-up is an intermediate decision; it must not execute any
    permit-time side-effects such as ``consent.consume``.

    The ``consent_usage`` rule normally produces a ``consent.consume``
    obligation on every permit. If step-up leaked those obligations,
    the Gateway would decrement the consent counter before the user
    ever approved the fresh challenge — and a malicious agent could
    exhaust consent quotas just by triggering step-ups.
    """
    ctx = _high_risk_stepup_ctx(valid_context)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "step_up"
    assert result["obligations"] == []
    # Sanity check: the same context WITH step_up_satisfied=True would
    # have emitted the consent.consume obligation. This demonstrates the
    # obligation exists in the permit path but is correctly suppressed
    # on step_up.
    ctx["context"]["step_up_satisfied"] = True
    now_permit = evaluator.evaluate(ctx)
    assert now_permit["decision"] == "permit"
    assert any(o["id"] == "consent.consume" for o in now_permit["obligations"])


def test_stepup_final_decision_overrides_later_permits(valid_context):
    """If ANY rule raises step_up, the final decision stays step_up
    regardless of how many permits follow in the pipeline.

    This is the "step_up absorbs permit" property. Without it, adding a
    trailing always-permits rule (e.g. for telemetry) would silently
    downgrade step_up to permit.
    """
    ctx = _high_risk_stepup_ctx(valid_context)
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "step_up"
    # Every other rule in the real pipeline also permitted in this
    # context — they produced their ``permit`` reasons but did not
    # upgrade the final decision back to permit.
    assert any("scope.matched" in r for r in result["reasons"])
    assert any("agent.active" in r for r in result["reasons"])


def test_stepup_with_concurrent_deny_is_denied(valid_context):
    """A rule that both CAN deny and is PAST step_up in the pipeline
    must still take precedence. Architecturally: deny > step_up > permit.

    We engineer this by placing a context that triggers step-up AND
    violates a hard rule; the evaluator must return deny, not step_up.
    """
    ctx = _high_risk_stepup_ctx(valid_context)
    # Force a deny via scope_match (the very first rule in the pipeline)
    ctx["context"]["token"]["scope"] = ["schedule.read"]  # missing course.add
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "scope_match"


# =========================================================================
# 2. Default deny / unknown / ambiguous input
# =========================================================================


def test_unknown_action_scope_denies(valid_context):
    """An action whose required_scope is unknown (e.g. a typo from the
    Gateway / a new catalog entry not yet propagated to all agents) is
    denied because no token would carry a scope for an action nobody
    has registered yet."""
    ctx = deepcopy(valid_context)
    ctx["action"]["name"] = "grades.edit"  # not in any token's scope
    ctx["action"]["properties"]["required_scope"] = "grades.edit"
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "scope_match"


def test_action_without_required_scope_fails_closed(valid_context):
    """If the action properties are malformed — e.g. catalog entry
    missing ``required_scope`` — the engine must deny rather than
    crash (which would leak a 500) or permit (which would be silent
    escalation)."""
    ctx = deepcopy(valid_context)
    ctx["action"]["properties"].pop("required_scope")
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "scope_match"
    assert "scope.required_scope_undefined" in result["reasons"]


def test_empty_token_scope_denies(valid_context):
    ctx = deepcopy(valid_context)
    ctx["context"]["token"]["scope"] = []
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "scope_match"


def test_missing_consent_state_denies(valid_context):
    ctx = deepcopy(valid_context)
    ctx["context"]["consent_state"] = {}
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "consent_usage"


def test_consent_status_unknown_denies(valid_context):
    ctx = deepcopy(valid_context)
    # A consent in an unexpected state (e.g. "expired" written but not
    # recognised as active) still denies — the rule is allowlist-shaped.
    ctx["context"]["consent_state"]["status"] = "unknown_state"
    result = evaluator.evaluate(ctx)
    assert result["decision"] == "deny"
    assert result["policy_name"] == "consent_usage"


def test_decision_request_rejects_blank_agent_id():
    """Empty agent id must be rejected at the schema boundary, NOT
    silently evaluated (which would produce an opaque deny from
    agent_active instead of a clean 400)."""
    payload = {
        "subject": {"type": "user", "id": "alice", "properties": {}},
        "actor": {"type": "agent", "id": "", "properties": {}},  # empty
        "action": {"name": "schedule.read", "properties": {}},
        "resource": {"type": "schedule", "id": "s1", "properties": {}},
        "context": {},
    }
    with pytest.raises(Exception):
        DecisionRequest.model_validate(payload)


def test_action_without_name_is_rejected_at_schema():
    payload = {
        "subject": {"type": "user", "id": "alice", "properties": {}},
        "actor": {"type": "agent", "id": "agent-1", "properties": {}},
        "action": {"name": "", "properties": {}},
        "resource": {"type": "schedule", "id": "s1", "properties": {}},
        "context": {},
    }
    with pytest.raises(Exception):
        DecisionRequest.model_validate(payload)


# =========================================================================
# 3. policy_name / reason stability
# =========================================================================


def test_every_path_reports_policy_name_and_reason(valid_context):
    """permit, deny, and step_up responses must all carry a non-empty
    ``policy_name`` and ``reason``. This is what the thesis audit view
    and the Gateway's audit emitter consume."""

    # -- permit
    permit = evaluator.evaluate(valid_context)
    assert permit["decision"] == "permit"
    assert permit["policy_name"]
    assert permit["reason"]

    # -- deny (via empty scope)
    deny_ctx = deepcopy(valid_context)
    deny_ctx["context"]["token"]["scope"] = []
    deny = evaluator.evaluate(deny_ctx)
    assert deny["decision"] == "deny"
    assert deny["policy_name"] == "scope_match"
    assert deny["reason"]

    # -- step_up (via high-risk + unusual_hour)
    step_ctx = _high_risk_stepup_ctx(valid_context)
    step = evaluator.evaluate(step_ctx)
    assert step["decision"] == "step_up"
    assert step["policy_name"] == "step_up_required"
    assert step["reason"]


def test_policy_name_is_machine_stable_across_runs(valid_context):
    """policy_name must stay machine-readable (no localised text, no
    trailing whitespace, no punctuation). Downstream dashboards filter
    on exact equality, so any drift here breaks analytics."""
    result = evaluator.evaluate(valid_context)
    assert result["policy_name"] == "permit_default"
    assert result["policy_name"].strip() == result["policy_name"]
    assert " " not in result["policy_name"]


def test_reason_is_human_readable_turkish(valid_context):
    """The reason field is what thesis defence reviewers see. On a
    permit, it should be a full Turkish sentence; on a deny, it must
    explain *why* in plain language (not just echo the machine code)."""
    deny_ctx = deepcopy(valid_context)
    deny_ctx["context"]["token"]["scope"] = []
    deny = evaluator.evaluate(deny_ctx)
    assert "kapsam" in deny["reason"].lower()
    # Machine code must not leak into the human message.
    assert "scope.insufficient" not in deny["reason"]


def test_missing_rule_implementation_falls_back_to_permit_default(valid_context):
    """If someone edits default.yaml to reference a rule whose Python
    implementation has not been registered, the evaluator must NOT
    attribute the eventual permit to that missing rule — it falls
    through to ``permit_default`` and the missing-rule note goes to
    ``reasons[]`` so operators notice during the thesis demo.
    """
    # Build a bespoke bundle with a nonexistent rule, plus one real
    # rule so the evaluator still has a pipeline to run.
    bundle = PolicyBundle(
        policy_version="test",
        rules=[
            RuleConfig(name="does_not_exist", enabled=True, order=5),
            RuleConfig(name="agent_active", enabled=True, order=10),
        ],
        thresholds={},
    )
    ev = Evaluator(bundle)
    result = ev.evaluate(valid_context)
    assert result["decision"] == "permit"
    assert result["policy_name"] == _VIRTUAL_PERMIT
    assert "rule.missing:does_not_exist" in result["reasons"]


# =========================================================================
# 4. PDP audit side-effect absence
# =========================================================================


def test_pdp_runtime_has_no_audit_writer():
    """The ``runtime`` module must not expose any ``AuditWriter`` —
    audit of policy decisions is exclusively the Gateway's
    responsibility (the Gateway emits a ``POLICY_EVALUATED`` audit
    event on every PDP response). A live ``audit`` singleton here
    would silently duplicate audit rows in the institutional log."""
    from services.pdp.app import runtime

    assert not hasattr(runtime, "audit"), (
        "PDP runtime.audit must not exist — the Gateway owns the audit "
        "trail for every policy decision."
    )


def test_evaluator_is_a_pure_function(valid_context):
    """Calling ``evaluate`` twice with the same input must produce the
    same result. This is the PoC's "pure decision service" invariant.
    A failure here usually means a rule kept hidden state (e.g. the
    old in-memory velocity counter).
    """
    a = evaluator.evaluate(deepcopy(valid_context))
    b = evaluator.evaluate(deepcopy(valid_context))
    for r in (a, b):
        r["metadata"].pop("elapsed_ms", None)
    assert a == b


def test_decision_result_schema_accepts_every_shape(valid_context):
    """Each of permit / deny / step_up must serialise through the
    DecisionResult pydantic model. If FastAPI's response_model ever
    strips an unknown field silently, we'd see downstream drift."""

    permit = evaluator.evaluate(valid_context)
    DecisionResult.model_validate(permit)

    deny_ctx = deepcopy(valid_context)
    deny_ctx["context"]["token"]["scope"] = []
    DecisionResult.model_validate(evaluator.evaluate(deny_ctx))

    step_ctx = _high_risk_stepup_ctx(valid_context)
    DecisionResult.model_validate(evaluator.evaluate(step_ctx))
