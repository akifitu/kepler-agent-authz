"""Scope rule: does the token carry the scope the action requires?

Fails closed on two ambiguous inputs:

* action has no ``required_scope`` declared — this means the Gateway
  sent an action the catalog does not define, or the catalog entry is
  missing its scope annotation. Permitting here would let any future
  mis-configured action slip through, so we deny with an explicit
  "scope_required_undefined" code.
* token scope list is missing or empty — then nothing is granted, and
  we fall into the standard "scope.insufficient" deny.
"""

from __future__ import annotations

from typing import Any

from ..rule_registry import RuleOutcome, register_rule


@register_rule("scope_match")
def scope_match(req: dict[str, Any], _thresholds: dict[str, Any]) -> RuleOutcome:
    action_props = req["action"].get("properties") or {}
    required = action_props.get("required_scope")
    if not required:
        return RuleOutcome(
            "deny",
            ["scope.required_scope_undefined"],
            message=(
                "Aksiyon tanımında zorunlu kapsam (required_scope) belirtilmemiş; "
                "güvenlik gereği işlem reddedildi."
            ),
        )

    scopes = (req["context"].get("token") or {}).get("scope") or []
    if required in scopes:
        return RuleOutcome(
            "permit",
            ["scope.matched"],
            message=f"Token, '{required}' kapsamını taşıyor.",
        )
    return RuleOutcome(
        "deny",
        [f"scope.insufficient:{required}"],
        message=(
            f"Bu işlem '{required}' kapsamını gerektiriyor; "
            "token bu kapsamı taşımıyor."
        ),
    )
