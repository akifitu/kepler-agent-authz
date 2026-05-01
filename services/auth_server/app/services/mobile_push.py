"""Webhook-based mobile push. In production this adapter would wrap FCM/APNS."""

from __future__ import annotations

import httpx

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import propagate_headers
from shared.kepler_common.logging_setup import get_logger

log = get_logger("auth-server.mobile_push")


async def push_approval_request(
    webhook_url: str,
    *,
    auth_req_id: str,
    user_id: str,
    agent_client_id: str,
    scope: list[str],
    action: str | None,
    resource: dict | None,
    risk_tier: str,
    binding_message: str | None,
) -> None:
    payload = {
        "auth_req_id": auth_req_id,
        "user_id": user_id,
        "agent_client_id": agent_client_id,
        "scope": scope,
        "action": action,
        "resource": resource,
        "risk_tier": risk_tier,
        "binding_message": binding_message,
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(webhook_url, json=payload, headers=propagate_headers())
        from ..runtime import audit

        request_id = propagate_headers().get("X-Request-ID", "unknown-request")
        audit.emit(
            EventType.MOBILE_PUSH_SENT,
            request_id=request_id,
            subject={"user_id": user_id},
            actor={"agent_client_id": agent_client_id},
            action=action,
            resource=resource,
            result="success",
            extra={"auth_req_id": auth_req_id},
        )
    except Exception as err:
        log.warning("mobile_push.failed", error=str(err), webhook=webhook_url)
