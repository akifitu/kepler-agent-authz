"""Rule registry with decorator-based registration.

Each rule is a pure function `rule(context) -> RuleOutcome`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RuleOutcome:
    # "permit": the rule is satisfied and evaluation can continue.
    # "deny": hard stop, request is rejected by policy.
    # "step_up": the rule cannot permit without an additional user approval;
    # the request is paused and the gateway is expected to create a CIBA
    # step-up challenge on the Auth Server before retrying.
    decision: str
    reasons: list[str] = field(default_factory=list)
    obligations: list[dict[str, Any]] = field(default_factory=list)
    # Optional single-sentence Turkish explanation. The evaluator lifts the
    # message of the terminating rule up to ``DecisionResult.reason`` so the
    # thesis UI / audit log has a human-readable verdict without parsing
    # ``reasons[]`` machine codes.
    message: str | None = None


RuleFn = Callable[[dict[str, Any], dict[str, Any]], RuleOutcome]


_REGISTRY: dict[str, RuleFn] = {}


def register_rule(name: str):
    def wrapper(fn: RuleFn) -> RuleFn:
        _REGISTRY[name] = fn
        return fn
    return wrapper


def get_rule(name: str) -> RuleFn | None:
    return _REGISTRY.get(name)


def all_rule_names() -> list[str]:
    return sorted(_REGISTRY.keys())
