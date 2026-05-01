from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


_TIER_ORDER = {"tier1": 1, "tier2": 2, "tier3": 3}


@register_rule("trust_tier")
def trust_tier(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    required = req["action"]["properties"].get("min_trust_tier", "tier1")
    agent_tier = req["actor"].get("properties", {}).get("trust_tier", "tier1")
    if _TIER_ORDER.get(agent_tier, 0) < _TIER_ORDER.get(required, 1):
        return RuleOutcome(
            "deny",
            [f"trust_tier.insufficient:{agent_tier}<{required}"],
            message=(
                f"Bu işlem en az '{required}' güven seviyesi gerektiriyor; "
                f"agent seviyesi '{agent_tier}'."
            ),
        )
    return RuleOutcome(
        "permit",
        ["trust_tier.sufficient"],
        message=f"Agent güven seviyesi '{agent_tier}' yeterli.",
    )
