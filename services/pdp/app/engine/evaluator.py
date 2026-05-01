"""Main PDP evaluator.

Execution order mirrors what the architecture chapter of the thesis
promises:

1. Rules are evaluated in the order configured in ``policies/default.yaml``.
2. A ``deny`` from any rule short-circuits: no later rule can "rescue" a
   denied request, and no obligations are emitted.
3. A ``step_up`` does *not* short-circuit — later rules may still deny —
   but it downgrades the final decision from ``permit`` to ``step_up``.
4. If no rule produces deny/step-up, the request is permitted and each
   permitting rule's obligations are collected.
5. The terminating rule's name and human-readable ``message`` are lifted
   to top-level ``policy_name`` / ``reason`` fields so the response is
   self-explanatory even if a caller ignores the rest of the payload.

The evaluator is purely functional over its inputs: the same request
produces the same result every time. Rules that need counters should
read them from ``request["context"]["risk_signals"]`` (populated by the
Gateway) rather than keeping their own state.
"""

from __future__ import annotations

import time
from typing import Any

from ..policies.loader import PolicyBundle
from .rule_registry import RuleOutcome, get_rule


# Policy names reserved for "no rule terminated the evaluation" cases.
# The evaluator attributes the decision to these virtual rules so that
# audit logs and the thesis dashboard never have to special-case a
# missing ``policy_name`` field.
_VIRTUAL_PERMIT = "permit_default"
_VIRTUAL_DENY = "deny_default"
_VIRTUAL_STEP_UP = "step_up_default"


class Evaluator:
    def __init__(self, policy: PolicyBundle):
        self.policy = policy
        self.ordered = sorted(
            [r for r in policy.rules if r.enabled], key=lambda r: r.order
        )

    # -- public API ---------------------------------------------------

    def evaluate(self, request: dict[str, Any]) -> dict[str, Any]:
        start = time.time()
        reasons: list[str] = []
        obligations: list[dict[str, Any]] = []
        step_up_reasons: list[str] = []
        step_up_rule: str | None = None
        step_up_message: str | None = None
        final_decision = "permit"

        for rc in self.ordered:
            fn = get_rule(rc.name)
            if fn is None:
                # A missing rule implementation is a deployment error, not
                # a policy outcome. We record it in ``reasons`` but do not
                # use it as a terminating decision — otherwise a typo in
                # ``default.yaml`` would silently permit every request.
                reasons.append(f"rule.missing:{rc.name}")
                continue

            outcome: RuleOutcome = fn(request, self.policy.thresholds)
            if outcome.decision == "deny":
                reasons.extend(outcome.reasons)
                return self._build(
                    decision="deny",
                    policy_name=rc.name,
                    reason=outcome.message
                    or self._fallback_reason("deny", outcome.reasons),
                    reasons=reasons,
                    obligations=[],
                    start=start,
                    terminated_by=rc.name,
                    step_up_reasons=step_up_reasons,
                )

            if outcome.decision == "step_up":
                # Record the FIRST step-up trigger (that's the rule that
                # actually caused the downgrade). Later step-up rules only
                # add their reasons to ``reasons[]`` for audit.
                step_up_reasons.extend(outcome.reasons)
                if step_up_rule is None:
                    step_up_rule = rc.name
                    step_up_message = outcome.message
                final_decision = "step_up"
                reasons.extend(outcome.reasons)
                continue

            # permit
            reasons.extend(outcome.reasons)
            obligations.extend(outcome.obligations)

        if final_decision == "step_up":
            return self._build(
                decision="step_up",
                policy_name=step_up_rule or _VIRTUAL_STEP_UP,
                reason=step_up_message
                or self._fallback_reason("step_up", step_up_reasons),
                reasons=reasons,
                obligations=[],  # step-up never emits obligations
                start=start,
                terminated_by=step_up_rule,
                step_up_reasons=step_up_reasons,
            )

        # No deny, no step-up — every rule permitted. If the policy bundle
        # is empty or disabled, this still returns a permit; operators who
        # want deny-by-default on an empty bundle can simply enable a
        # catch-all deny rule as the last entry.
        return self._build(
            decision="permit",
            policy_name=_VIRTUAL_PERMIT,
            reason="Tüm policy kuralları karşılandı; işlem onaylandı.",
            reasons=reasons,
            obligations=obligations,
            start=start,
            terminated_by=None,
            step_up_reasons=step_up_reasons,
        )

    # -- helpers ------------------------------------------------------

    def _build(
        self,
        *,
        decision: str,
        policy_name: str,
        reason: str,
        reasons: list[str],
        obligations: list[dict[str, Any]],
        start: float,
        terminated_by: str | None,
        step_up_reasons: list[str],
    ) -> dict[str, Any]:
        return {
            "decision": decision,
            "policy_name": policy_name,
            "reason": reason,
            "reasons": reasons,
            "obligations": obligations,
            "metadata": {
                "evaluator_version": "1.0",
                "policy_version": self.policy.policy_version,
                "elapsed_ms": (time.time() - start) * 1000,
                "terminated_by": terminated_by,
                "step_up_reasons": step_up_reasons,
            },
        }

    @staticmethod
    def _fallback_reason(decision: str, reasons: list[str]) -> str:
        # Used when a rule returned a non-permit without a human message.
        # We still want a clean Turkish sentence in the response so the
        # audit / thesis UI never has to render a machine code directly.
        first = reasons[0] if reasons else "(gerekçe belirtilmedi)"
        if decision == "deny":
            return f"İşlem policy gereği reddedildi ({first})."
        if decision == "step_up":
            return f"İşlem ek kullanıcı onayı gerektiriyor ({first})."
        return f"Karar: {decision} ({first})"
