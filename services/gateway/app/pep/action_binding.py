"""Cryptographic binding checks between the delegated token and the request.

The Auth Server may mint a narrow, **action-bound** token carrying ``action``
and ``resource`` claims — especially for high-risk writes such as ``course.add``
and ``course.drop``. This module verifies that the HTTP request the agent is
actually making matches what the user consented to and what the token was
minted for.

These are PEP-layer invariants and deliberately live *before* the PDP is
consulted. If the token says "you may drop CRN 21234 for student 090220101",
even an agent that somehow got a permit from PDP for ``course.drop`` cannot
redirect the call to a different student or CRN — the gateway will refuse.

Invariants enforced here (for thesis defensibility):

    INV-BIND-1  required scope ⊆ token.scope
    INV-BIND-2  if spec.requires_action_binding → token.action == request.action
    INV-BIND-3  if spec.requires_action_binding → token.resource matches the
                ``student_id`` / ``course_id`` in the request body
    INV-BIND-4  token.risk_tier ≥ action.risk_tier (cannot use a low-risk
                token to invoke a high-risk action)
"""

from __future__ import annotations

from typing import Any

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.errors import (
    PolicyDeniedError,
    ScopeInsufficientError,
    TokenInvalidError,
)
from shared.kepler_common.jwt_types import AccessTokenPayload

# Risk tier order — higher index == higher risk. A token minted with
# ``risk_tier=low`` must never be usable for a ``risk_tier=high`` action.
_RISK_ORDER = {"low": 0, "high": 1}


def enforce(
    *,
    spec: ActionSpec,
    request_action: str,
    resource_body: dict[str, Any],
    token: AccessTokenPayload,
) -> None:
    """Run all binding invariants. Raises on any violation.

    Raises
    ------
    ScopeInsufficientError
        Token scope does not cover the action's required scope.
    TokenInvalidError
        Token has an ``action``/``resource`` claim that does not match the
        request, or its risk tier is below what the action demands.
    PolicyDeniedError
        Structural mismatch that cannot be fixed by scope expansion (e.g.
        action-bound token used for a different action).
    """
    _check_scope(spec, token)
    _check_risk_tier(spec, token)
    if spec.requires_action_binding:
        _check_action_claim(request_action, token)
        _check_resource_binding(spec, resource_body, token)


def _check_scope(spec: ActionSpec, token: AccessTokenPayload) -> None:
    scopes = set(token.scope_list())
    if spec.required_scope not in scopes:
        raise ScopeInsufficientError(
            f"scope_missing:{spec.required_scope}",
            reason_code=f"scope.missing:{spec.required_scope}",
        )


def _check_risk_tier(spec: ActionSpec, token: AccessTokenPayload) -> None:
    if _RISK_ORDER[token.risk_tier] < _RISK_ORDER[spec.risk_tier]:
        raise TokenInvalidError(
            f"token_risk_tier_below_action:{token.risk_tier}<{spec.risk_tier}",
            reason_code="token.risk_tier_insufficient",
        )


def _check_action_claim(request_action: str, token: AccessTokenPayload) -> None:
    if token.action is None:
        raise PolicyDeniedError(
            "action_binding_required_but_token_unbound",
            reason_code="token.action_missing",
        )
    if token.action != request_action:
        raise PolicyDeniedError(
            f"action_mismatch:token={token.action} request={request_action}",
            reason_code="token.action_mismatch",
        )


def _check_resource_binding(
    spec: ActionSpec,
    resource_body: dict[str, Any],
    token: AccessTokenPayload,
) -> None:
    if token.resource is None:
        raise PolicyDeniedError(
            "resource_binding_required_but_missing",
            reason_code="token.resource_missing",
        )
    bound = token.resource.model_dump(exclude_none=True)

    for field in ("student_id", "course_id"):
        token_value = bound.get(field)
        req_value = resource_body.get(field)
        if token_value is None:
            continue
        if req_value != token_value:
            raise PolicyDeniedError(
                f"resource.{field}_mismatch:token={token_value} request={req_value}",
                reason_code=f"token.resource_mismatch:{field}",
            )

    if bound.get("type") and bound["type"] != spec.resource_type:
        raise PolicyDeniedError(
            f"resource.type_mismatch:token={bound['type']} action={spec.resource_type}",
            reason_code="token.resource_type_mismatch",
        )
