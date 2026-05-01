from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("action_binding_match")
def action_binding_match(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    action = req["action"]
    requires_binding = action["properties"].get("requires_action_binding", False)
    token = req["context"]["token"]
    bound_action = token.get("action")
    bound_resource = token.get("resource") or {}
    req_action = action["name"]
    req_resource_props = req["resource"].get("properties", {})

    if not requires_binding and not bound_action:
        return RuleOutcome(
            "permit",
            ["action_binding.not_required"],
            message="Bu işlem için aksiyon-bağlı token zorunlu değil.",
        )

    if requires_binding and not bound_action:
        return RuleOutcome(
            "deny",
            [f"action_binding.missing:{req_action}"],
            message=(
                f"'{req_action}' yüksek riskli bir işlem; aksiyon-bağlı "
                "tek kullanımlık token gerekiyor."
            ),
        )

    if bound_action and bound_action != req_action:
        return RuleOutcome(
            "deny",
            [f"action_binding.mismatch:{bound_action}!={req_action}"],
            message=(
                f"Token '{bound_action}' için imzalanmış; '{req_action}' "
                "için kullanılamaz."
            ),
        )

    for key in ("student_id", "course_id"):
        b_val = bound_resource.get(key)
        r_val = req_resource_props.get(key)
        if b_val and r_val and b_val != r_val:
            return RuleOutcome(
                "deny",
                [f"action_binding.resource_mismatch:{key}:{b_val}!={r_val}"],
                message=(
                    f"Token '{key}={b_val}' kaynağına bağlı; istek "
                    f"'{r_val}' üzerinde çalıştırılamaz."
                ),
            )

    return RuleOutcome(
        "permit",
        ["action_binding.matched"],
        message="Token'ın aksiyon ve kaynak bağlaması isteğiyle birebir eşleşiyor.",
    )
