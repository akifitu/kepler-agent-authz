from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("agent_active")
def agent_active(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    props = req["actor"].get("properties") or {}
    if props.get("is_active") is False:
        return RuleOutcome(
            "deny",
            ["agent.inactive"],
            message="Agent askıya alınmış; hiçbir işlem yapamaz.",
        )
    return RuleOutcome(
        "permit",
        ["agent.active"],
        message="Agent kaydı aktif.",
    )
