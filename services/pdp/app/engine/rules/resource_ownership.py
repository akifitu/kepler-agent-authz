from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("resource_ownership")
def resource_ownership(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    """Guard: the student_id in the request must match the user's student id.

    The authoritative mapping (user_id → kepler_student_id) is injected by the
    Gateway via ``subject.properties.kepler_student_id`` — which is resolved
    from the Auth Server during token introspection. The PDP stays a pure
    decision function that only inspects the request context.
    """
    resource_props = req["resource"].get("properties") or {}
    target_student_id = resource_props.get("student_id")
    if target_student_id is None:
        return RuleOutcome(
            "permit",
            ["resource_ownership.no_student_id"],
            message="İstek, öğrenci bazlı bir kaynağı hedeflemiyor.",
        )

    subject_props = req["subject"].get("properties") or {}
    expected = subject_props.get("kepler_student_id")
    if expected is None:
        return RuleOutcome(
            "deny",
            ["resource_ownership.unknown_subject_student_id"],
            message=(
                "Token'ın bağlı olduğu kullanıcının Kepler öğrenci numarası "
                "çözümlenemedi; kaynak sahipliği doğrulanamaz."
            ),
        )
    if target_student_id != expected:
        return RuleOutcome(
            "deny",
            [f"resource.cross_user_access:{target_student_id}!={expected}"],
            message=(
                "Bu token başka bir öğrencinin kaynağına erişmek için kullanılamaz."
            ),
        )
    return RuleOutcome(
        "permit",
        ["resource_ownership.matched"],
        message="İstek, token sahibinin kendi kaynağını hedefliyor.",
    )
