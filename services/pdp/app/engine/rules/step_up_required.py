"""Step-up requirement rule.

High-risk actions (``course.add``, ``course.drop``) already went through CIBA
once when the token was minted. However, *contextual* risk can emerge later:
the request arrives at an unusual hour, the agent's velocity has spiked, or a
replay is suspected. In those cases we do not permit the write outright — but
we do not want to hard-deny either, because the user may legitimately want to
confirm. This rule returns ``step_up`` which the Gateway translates into a
fresh CIBA challenge so the user can approve the specific request on their
mobile device.

Once the user approves the step-up challenge, the agent re-invokes the
action with the fresh token (action+resource bound to the specific write).
Since each step-up challenge is single-use, a compromised token cannot coast
through a forged approval later.
"""

from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule

_HIGH_RISK_SIGNALS = ("unusual_hour", "high_velocity", "replay_suspected")


@register_rule("step_up_required")
def step_up_required(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    action_props = req["action"].get("properties") or {}
    if action_props.get("risk_tier") != "high":
        return RuleOutcome(
            "permit",
            ["step_up.not_required:low_risk"],
            message="Düşük riskli işlem; ek onay gerekmiyor.",
        )

    ctx = req["context"]
    signals = ctx.get("risk_signals") or {}
    triggered = [s for s in _HIGH_RISK_SIGNALS if bool(signals.get(s))]
    if not triggered:
        return RuleOutcome(
            "permit",
            ["step_up.not_required:no_contextual_risk"],
            message="Bağlamsal risk sinyali yok; mevcut onay yeterli.",
        )

    # The gateway marks a request as "already stepped up" by forwarding the
    # fresh approval id in the context; if present we consider the step-up
    # challenge satisfied and let the request through.
    if ctx.get("step_up_satisfied"):
        return RuleOutcome(
            "permit",
            ["step_up.satisfied"],
            message="Kullanıcı bu istek için yeni bir onay verdi.",
        )

    human = {
        "unusual_hour": "alışılmadık saat",
        "high_velocity": "yüksek istek hızı",
        "replay_suspected": "tekrar şüphesi",
    }
    triggered_tr = ", ".join(human.get(s, s) for s in triggered)
    return RuleOutcome(
        "step_up",
        [f"step_up.required:{','.join(triggered)}"],
        message=(
            f"Bağlamsal risk sinyali ({triggered_tr}) tespit edildi; "
            "kullanıcıdan tek seferlik ek onay alınması gerekiyor."
        ),
    )
