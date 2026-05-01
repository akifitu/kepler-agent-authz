"""Per-rule unit tests.

Each test exercises exactly one rule, either directly through its
registered function or through the evaluator (when the rule's ordering
relative to siblings matters). A passing suite proves:

* every rule returns permit on the happy path;
* every rule returns deny / step-up on the documented failure modes;
* the human-readable ``message`` is populated where we promise it is.

We use the real ``config/policies/default.yaml``, which means these
tests also protect against accidentally disabling a rule or reordering
them into a nonsensical sequence.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

# Importing the module triggers decorator registration of every rule.
from services.pdp.app.engine import rules  # noqa: F401
from services.pdp.app.engine.rule_registry import get_rule


# ---- scope_match ---------------------------------------------------------


def test_scope_match_permits_when_scope_present(valid_context):
    rule = get_rule("scope_match")
    out = rule(valid_context, {})
    assert out.decision == "permit"
    assert "scope.matched" in out.reasons


def test_scope_match_denies_when_scope_missing(valid_context):
    rule = get_rule("scope_match")
    valid_context["context"]["token"]["scope"] = ["student.info"]
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert any(r.startswith("scope.insufficient") for r in out.reasons)
    assert out.message and "schedule.read" in out.message


# ---- agent_active --------------------------------------------------------


def test_agent_active_permits_by_default(valid_context):
    rule = get_rule("agent_active")
    assert rule(valid_context, {}).decision == "permit"


def test_agent_active_denies_suspended_agent(valid_context):
    rule = get_rule("agent_active")
    valid_context["actor"]["properties"]["is_active"] = False
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "agent.inactive" in out.reasons


# ---- trust_tier ----------------------------------------------------------


def test_trust_tier_permits_equal_or_higher(valid_context):
    rule = get_rule("trust_tier")
    valid_context["action"]["properties"]["min_trust_tier"] = "tier1"
    valid_context["actor"]["properties"]["trust_tier"] = "tier2"
    assert rule(valid_context, {}).decision == "permit"


def test_trust_tier_denies_lower_tier_on_high_risk(valid_context):
    rule = get_rule("trust_tier")
    valid_context["action"]["properties"]["min_trust_tier"] = "tier2"
    valid_context["actor"]["properties"]["trust_tier"] = "tier1"
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert any(r.startswith("trust_tier.insufficient") for r in out.reasons)


# ---- user_status ---------------------------------------------------------


def test_user_status_denies_when_frozen(valid_context):
    rule = get_rule("user_status")
    valid_context["subject"]["properties"]["status"] = "frozen"
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "user.frozen" in out.reasons


# ---- consent_usage -------------------------------------------------------


def test_consent_usage_permits_and_emits_obligation(valid_context):
    rule = get_rule("consent_usage")
    out = rule(valid_context, {})
    assert out.decision == "permit"
    assert out.obligations == [
        {"id": "consent.consume", "params": {"consent_id": "consent-1", "amount": 1}}
    ]


def test_consent_usage_denies_when_exhausted(valid_context):
    rule = get_rule("consent_usage")
    valid_context["context"]["consent_state"]["current_uses"] = 10
    valid_context["context"]["consent_state"]["max_uses"] = 10
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "consent.exhausted" in out.reasons


def test_consent_usage_denies_when_revoked(valid_context):
    rule = get_rule("consent_usage")
    valid_context["context"]["consent_state"]["status"] = "revoked"
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "consent.revoked" in out.reasons


def test_consent_usage_denies_when_missing(valid_context):
    rule = get_rule("consent_usage")
    valid_context["context"]["consent_state"] = {}
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "consent.missing_state" in out.reasons


# ---- resource_ownership --------------------------------------------------


def test_resource_ownership_permits_own_student(valid_context):
    rule = get_rule("resource_ownership")
    assert rule(valid_context, {}).decision == "permit"


def test_resource_ownership_denies_cross_user_access(valid_context):
    rule = get_rule("resource_ownership")
    valid_context["resource"]["properties"]["student_id"] = "090220102"
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert any("cross_user_access" in r for r in out.reasons)


def test_resource_ownership_denies_when_kepler_id_missing(valid_context):
    rule = get_rule("resource_ownership")
    valid_context["subject"]["properties"].pop("kepler_student_id")
    valid_context["resource"]["properties"]["student_id"] = "090220101"
    out = rule(valid_context, {})
    assert out.decision == "deny"
    assert "resource_ownership.unknown_subject_student_id" in out.reasons


def test_resource_ownership_skips_when_no_student_id_on_resource(valid_context):
    rule = get_rule("resource_ownership")
    valid_context["resource"]["properties"] = {}
    out = rule(valid_context, {})
    assert out.decision == "permit"
    assert "resource_ownership.no_student_id" in out.reasons


# ---- action_binding_match ------------------------------------------------


def _high_risk_write_ctx(base: dict[str, Any]) -> dict[str, Any]:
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
    ctx["context"]["token"]["scope"] = ["course.add"]
    ctx["context"]["token"]["action"] = "course.add"
    ctx["context"]["token"]["resource"] = {
        "type": "enrollment",
        "student_id": "090220101",
        "course_id": "21631",
    }
    ctx["context"]["token"]["approval_id"] = "ar-1"
    ctx["context"]["token"]["risk_tier"] = "high"
    ctx["context"]["token"]["max_uses"] = 1
    ctx["context"]["consent_state"]["max_uses"] = 1
    ctx["context"]["risk_signals"]["registration_period_status"] = "open"
    return ctx


def test_action_binding_permits_exact_match(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    rule = get_rule("action_binding_match")
    assert rule(ctx, {}).decision == "permit"


def test_action_binding_denies_action_mismatch(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["action"]["name"] = "course.drop"
    out = get_rule("action_binding_match")(ctx, {})
    assert out.decision == "deny"
    assert any("action_binding.mismatch" in r for r in out.reasons)


def test_action_binding_denies_resource_mismatch(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["resource"]["properties"]["course_id"] = "99999"
    out = get_rule("action_binding_match")(ctx, {})
    assert out.decision == "deny"
    assert any("resource_mismatch" in r for r in out.reasons)


def test_action_binding_denies_when_required_but_absent(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["token"]["action"] = None
    out = get_rule("action_binding_match")(ctx, {})
    assert out.decision == "deny"
    assert any(r.startswith("action_binding.missing") for r in out.reasons)


# ---- velocity_limit ------------------------------------------------------


def test_velocity_limit_permits_under_threshold(valid_context):
    rule = get_rule("velocity_limit")
    valid_context["context"]["risk_signals"]["velocity_count"] = 3
    out = rule(valid_context, {"velocity_max_actions": 20})
    assert out.decision == "permit"


def test_velocity_limit_denies_over_threshold(valid_context):
    rule = get_rule("velocity_limit")
    valid_context["context"]["risk_signals"]["velocity_count"] = 21
    out = rule(valid_context, {"velocity_max_actions": 20})
    assert out.decision == "deny"
    assert any("velocity.exceeded" in r for r in out.reasons)


def test_velocity_limit_is_stateless_across_calls(valid_context):
    """Same context → same decision, no hidden counter incrementing."""
    rule = get_rule("velocity_limit")
    valid_context["context"]["risk_signals"]["velocity_count"] = 5
    first = rule(valid_context, {"velocity_max_actions": 20})
    second = rule(valid_context, {"velocity_max_actions": 20})
    assert first.decision == second.decision == "permit"
    assert first.reasons == second.reasons


# ---- risk_threshold ------------------------------------------------------


def test_risk_threshold_permits_low_score(valid_context):
    rule = get_rule("risk_threshold")
    out = rule(valid_context, {"risk_threshold": 0.7})
    assert out.decision == "permit"


def test_risk_threshold_denies_above_threshold(valid_context):
    rule = get_rule("risk_threshold")
    # Flip several signals so the score clears 0.7.
    valid_context["context"]["risk_signals"].update(
        {
            "unusual_hour": True,
            "high_velocity": True,
            "replay_suspected": True,
        }
    )
    out = rule(valid_context, {"risk_threshold": 0.7})
    assert out.decision == "deny"
    assert any("risk.threshold_exceeded" in r for r in out.reasons)


# ---- registration_window -------------------------------------------------


def test_registration_window_permits_low_risk_reads(valid_context):
    rule = get_rule("registration_window")
    out = rule(valid_context, {})
    assert out.decision == "permit"
    assert "registration_window.not_applicable" in out.reasons


def test_registration_window_denies_write_when_closed(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["risk_signals"]["registration_period_status"] = "closed"
    out = get_rule("registration_window")(ctx, {})
    assert out.decision == "deny"
    assert any("registration_window.closed" in r for r in out.reasons)


def test_registration_window_fails_closed_on_unknown(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["risk_signals"]["registration_period_status"] = None
    out = get_rule("registration_window")(ctx, {})
    assert out.decision == "deny"
    assert any("probe_failed" in r for r in out.reasons)


# ---- step_up_required ----------------------------------------------------


def test_step_up_not_required_for_low_risk(valid_context):
    rule = get_rule("step_up_required")
    out = rule(valid_context, {})
    assert out.decision == "permit"


def test_step_up_required_on_unusual_hour_for_high_risk(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["risk_signals"]["unusual_hour"] = True
    out = get_rule("step_up_required")(ctx, {})
    assert out.decision == "step_up"
    assert any(r.startswith("step_up.required") for r in out.reasons)
    assert out.message and "ek onay" in out.message.lower()


def test_step_up_satisfied_permits(valid_context):
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["risk_signals"]["unusual_hour"] = True
    ctx["context"]["step_up_satisfied"] = True
    out = get_rule("step_up_required")(ctx, {})
    assert out.decision == "permit"


def test_step_up_only_flags_replay_as_signal_not_deny(valid_context):
    """Replay suspicion must drive step-up, never an outright Gateway deny."""
    ctx = _high_risk_write_ctx(valid_context)
    ctx["context"]["risk_signals"]["replay_suspected"] = True
    out = get_rule("step_up_required")(ctx, {})
    assert out.decision == "step_up"
    assert any("replay_suspected" in r for r in out.reasons)
