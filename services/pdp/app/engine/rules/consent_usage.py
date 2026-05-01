from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("consent_usage")
def consent_usage(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    state = req["context"].get("consent_state") or {}
    if not state:
        return RuleOutcome(
            "deny",
            ["consent.missing_state"],
            message="Bu token'a bağlı bir onay kaydı bulunamadı.",
        )
    status = state.get("status")
    if status != "active":
        return RuleOutcome(
            "deny",
            [f"consent.{status or 'unknown'}"],
            message=f"Onay durumu '{status or 'bilinmiyor'}' olduğu için reddedildi.",
        )

    current_uses = int(state.get("current_uses", 0))
    max_uses = int(state.get("max_uses", 1))
    if current_uses >= max_uses:
        return RuleOutcome(
            "deny",
            ["consent.exhausted"],
            message=f"Onayın izin verdiği {max_uses} kullanım hakkı tükenmiş.",
        )

    consent_id = state.get("consent_id")
    obligation = {
        "id": "consent.consume",
        "params": {"consent_id": consent_id, "amount": 1},
    }
    return RuleOutcome(
        "permit",
        ["consent.available"],
        obligations=[obligation],
        message="Aktif ve kullanım hakkı kalmış bir onay bulundu.",
    )
