"""Velocity-limit rule (pure, side-effect free).

The actual sliding-window counter is maintained by the Gateway's
``RiskCollector`` and forwarded in ``context.risk_signals.velocity_count``.
The PDP only compares that number to the configured hard-deny threshold.

This split matters for the thesis: the PDP MUST NOT mutate state during
evaluation (no in-memory counters, no writes). Otherwise the same context
could produce a different decision on a second call, defeating the
"deterministic, side-effect-free policy engine" property we claim in the
architecture chapter.
"""

from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("velocity_limit")
def velocity_limit(req: dict[str, Any], thresholds: dict[str, Any]) -> RuleOutcome:
    max_actions = int(thresholds.get("velocity_max_actions", 20))
    signals = (req["context"].get("risk_signals") or {})
    count = signals.get("velocity_count")
    if count is None:
        # Gateway is the authoritative velocity source; if the signal is
        # missing we treat it as "unknown but safe enough to evaluate",
        # because denying here would block every test / fresh process
        # whose counter has not yet been populated.
        return RuleOutcome(
            "permit",
            ["velocity.unknown"],
            message="İstek hızı bilgisi bu çağrıda yok; bu kural atlandı.",
        )
    count = int(count)
    if count > max_actions:
        return RuleOutcome(
            "deny",
            [f"velocity.exceeded:{count}>{max_actions}"],
            message=(
                f"Bu agent son zaman diliminde çok fazla istek attı "
                f"({count} > {max_actions}); işlem reddedildi."
            ),
        )
    return RuleOutcome(
        "permit",
        [f"velocity.ok:{count}"],
        message=f"Agent istek hızı normal aralıkta ({count}/{max_actions}).",
    )
