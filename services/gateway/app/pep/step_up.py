"""Step-up challenge hint builder.

When the PDP returns ``decision: step_up``, the Gateway responds ``202
Accepted`` with a *hint* instructing the agent how to obtain a fresh,
action-bound, high-risk token from the Auth Server.

Design rationale
----------------
The Gateway deliberately does NOT initiate CIBA on the agent's behalf:

1. Only the agent possesses its ``client_secret``; preserving that boundary
   keeps credential exposure minimal (the agent is the only party holding
   authentication material for itself).
2. Agents are intended to be arbitrary third-party software; forcing the
   Gateway to cache their credentials or impersonate them in CIBA would
   collapse the delegation-over-impersonation principle for the PEP layer.
3. The user still sees the approval on the Mobile App signed by the same
   Auth Server, so the trusted channel is preserved.

The agent is expected to:

1. Start CIBA at ``auth_server/v1/authz/ciba`` using the hinted ``action``
   and ``resource`` payload.
2. Poll until the user approves on their mobile device.
3. Retry the original ``/v1/actions/<name>`` call with the new token, which
   will carry the fresh ``approval_id`` and be single-use.

The PDP will then see ``context.step_up_satisfied=true`` (set by the
Gateway based on the token's ``approval_id``) and permit the request.
"""

from __future__ import annotations

from typing import Any

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.jwt_types import AccessTokenPayload


def build_hint(
    *,
    auth_server_url: str,
    spec: ActionSpec,
    resource_body: dict[str, Any],
    token: AccessTokenPayload,
    reasons: list[str],
) -> dict[str, Any]:
    """Return the JSON body the Gateway sends with the 202 response."""
    return {
        "status": "step_up_required",
        "reasons": reasons,
        "challenge": {
            "ciba_endpoint": f"{auth_server_url.rstrip('/')}/v1/authz/ciba",
            "token_endpoint": f"{auth_server_url.rstrip('/')}/v1/authz/token",
            # The scope must be exactly what the action requires; no
            # over-broad re-consent.
            "required_scope": spec.required_scope,
            "action": spec.name,
            "resource": {
                "type": spec.resource_type,
                **resource_body,
            },
            # Human-readable binding message to surface on the Mobile App.
            "binding_message": _binding_message(spec, resource_body, token),
        },
    }


def _binding_message(
    spec: ActionSpec, resource_body: dict[str, Any], token: AccessTokenPayload
) -> str:
    parts = [f"{spec.name} for user {token.sub}"]
    if "course_id" in resource_body:
        parts.append(f"CRN={resource_body['course_id']}")
    if "student_id" in resource_body:
        parts.append(f"student={resource_body['student_id']}")
    return " · ".join(parts)
