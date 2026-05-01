"""Registration-window guard.

Course add/drop actions (risk_tier=high, scope=course.add/course.drop) are
only meaningful while Kepler's registration period is open. Even if the user
had authorised the action, Kepler would refuse it with HTTP 409. Catching
this at the PDP produces a cleaner audit trail and avoids wasted round-trips.

The Gateway collects the current registration-period status from Kepler
Twin and puts it in ``context.risk_signals.registration_period_status``.
A value of ``"unknown"`` means the probe failed — we fail-closed and deny.
"""

from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("registration_window")
def registration_window(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    action_props = req["action"].get("properties") or {}
    if action_props.get("risk_tier") != "high":
        return RuleOutcome(
            "permit",
            ["registration_window.not_applicable"],
            message="Bu işlem için kayıt dönemi kontrolü uygulanmaz.",
        )

    scope = action_props.get("required_scope") or ""
    if scope not in ("course.add", "course.drop"):
        return RuleOutcome(
            "permit",
            ["registration_window.not_applicable"],
            message="Bu işlem ders kayıt dönemine bağlı değil.",
        )

    signals = (req["context"].get("risk_signals") or {})
    status = signals.get("registration_period_status")
    if status == "open":
        return RuleOutcome(
            "permit",
            ["registration_window.open"],
            message="Ders kayıt dönemi açık.",
        )
    if status in (None, "unknown"):
        return RuleOutcome(
            "deny",
            ["registration_window.probe_failed:fail_closed"],
            message=(
                "Ders kayıt dönemi bilgisi alınamadı; güvenlik gereği yazma "
                "işlemleri reddedildi (fail-closed)."
            ),
        )
    return RuleOutcome(
        "deny",
        [f"registration_window.closed:{status}"],
        message="Ders kayıt dönemi kapalı; yazma işlemi bu dönem dışında yapılamaz.",
    )
