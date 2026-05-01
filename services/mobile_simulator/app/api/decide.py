from __future__ import annotations

from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, HTTPException

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id, propagate_headers

from ..config import settings
from ..device.signer import sign_decision
from ..inbox import inbox
from ..runtime import audit, device

router = APIRouter(prefix="/approvals", tags=["decide"])


async def _submit(auth_req_id: str, decision: str) -> dict:
    entry = inbox.get(auth_req_id)
    if not entry:
        raise HTTPException(404, "not_in_inbox")

    ts = datetime.now(UTC).isoformat()
    signature = sign_decision(
        device,
        device_id=settings.device_id,
        auth_req_id=auth_req_id,
        decision=decision,
        ts=ts,
    )
    body = {
        "device_id": settings.device_id,
        "decision": decision,
        "ts": ts,
        "signature": signature,
        "signature_alg": "Ed25519",
    }

    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(
            f"{settings.auth_server_url}/v1/approvals/{auth_req_id}/decision",
            json=body,
            headers=propagate_headers(),
        )
    if resp.status_code >= 400:
        raise HTTPException(resp.status_code, resp.text)

    inbox.pop(auth_req_id)

    audit.emit(
        EventType.APPROVAL_APPROVED if decision == "approve" else EventType.APPROVAL_DENIED,
        request_id=get_request_id(),
        subject={"user_id": entry.get("user_id")},
        actor={"agent_client_id": entry.get("agent_client_id")},
        extra={"auth_req_id": auth_req_id, "device_id": settings.device_id},
        result="success",
    )
    return {"status": "submitted", "auth_req_id": auth_req_id, "decision": decision}


@router.post("/{auth_req_id}/approve")
async def approve(auth_req_id: str):
    return await _submit(auth_req_id, "approve")


@router.post("/{auth_req_id}/deny")
async def deny(auth_req_id: str):
    return await _submit(auth_req_id, "deny")
