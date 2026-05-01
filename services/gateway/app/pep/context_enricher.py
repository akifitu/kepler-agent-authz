"""Build the AuthZEN decision context for the PDP call."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import Request

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.jwt_types import AccessTokenPayload


def build_decision_request(
    *,
    request: Request,
    request_id: str,
    action_spec: ActionSpec,
    resource_body: dict[str, Any],
    token_payload: AccessTokenPayload,
    introspection: dict[str, Any],
    agent_props: dict[str, Any],
    risk_signals: dict[str, Any],
    step_up_satisfied: bool,
) -> dict[str, Any]:
    resource_id = resource_body.get("course_id") or resource_body.get("student_id") or ""

    subject_state = introspection.get("subject_state") or {}
    subject_properties: dict[str, Any] = {
        "status": subject_state.get("status", "active"),
    }
    if subject_state.get("kepler_student_id"):
        subject_properties["kepler_student_id"] = subject_state["kepler_student_id"]

    return {
        "subject": {
            "type": "user",
            "id": token_payload.sub,
            "properties": subject_properties,
        },
        "actor": {
            "type": "agent",
            "id": token_payload.act.sub,
            "properties": agent_props,
        },
        "action": {
            "name": action_spec.name,
            "properties": {
                "risk_tier": action_spec.risk_tier,
                "required_scope": action_spec.required_scope,
                "min_trust_tier": action_spec.min_trust_tier,
                "requires_action_binding": action_spec.requires_action_binding,
            },
        },
        "resource": {
            "type": action_spec.resource_type,
            "id": resource_id,
            "properties": resource_body,
        },
        "context": {
            "request_id": request_id,
            "ip": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent"),
            "ts": datetime.now(UTC).isoformat(),
            # step_up_satisfied is computed by the Gateway's step-up binding
            # checker — it is true only when the approval record in the Auth
            # Server (a) exists, (b) is status=approved, (c) is bound to the
            # exact user/agent/action/resource in this request, and (d) was
            # decided within the freshness window. The PDP's
            # ``step_up_required`` rule honours this so that the user is not
            # asked to approve twice for the same request.
            "step_up_satisfied": step_up_satisfied,
            "token": {
                "jti": token_payload.jti,
                "consent_id": token_payload.consent_id,
                "scope": token_payload.scope_list(),
                "action": token_payload.action,
                "resource": token_payload.resource.model_dump(exclude_none=True) if token_payload.resource else None,
                "approval_id": token_payload.approval_id,
                "max_uses": token_payload.max_uses,
                "risk_tier": token_payload.risk_tier,
                "exp": token_payload.exp,
            },
            "consent_state": introspection.get("consent_state") or {},
            "risk_signals": risk_signals,
        },
    }
