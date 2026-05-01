from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("risk_threshold")
def risk_threshold(req: dict[str, Any], thresholds: dict[str, Any]) -> RuleOutcome:
    from ...risk.signals import score

    threshold = float(thresholds.get("risk_threshold", 0.7))
    risk_signals = req["context"].get("risk_signals") or {}
    s = score(risk_signals)
    if s >= threshold:
        return RuleOutcome(
            "deny",
            [f"risk.threshold_exceeded:{s:.2f}>={threshold:.2f}"],
            message=(
                f"Bağlamsal risk skoru {s:.2f}, eşik {threshold:.2f}; "
                "işlem reddedildi."
            ),
        )
    return RuleOutcome(
        "permit",
        [f"risk.ok:{s:.2f}"],
        message=f"Bağlamsal risk skoru kabul edilebilir düzeyde ({s:.2f}).",
    )
