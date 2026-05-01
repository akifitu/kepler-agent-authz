from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("user_status")
def user_status(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    status = req["subject"].get("properties", {}).get("status", "active")
    if status != "active":
        return RuleOutcome(
            "deny",
            [f"user.{status}"],
            message=f"Kullanıcının hesap durumu '{status}' olduğu için işlem reddedildi.",
        )
    return RuleOutcome(
        "permit",
        ["user.active"],
        message="Kullanıcı aktif.",
    )
