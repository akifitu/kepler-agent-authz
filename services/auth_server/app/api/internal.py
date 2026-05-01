"""Internal endpoints used by the Gateway (PEP) for binding checks.

These are NOT reachable from public clients. They require a shared-secret
``X-Service-Token`` header that matches ``AUTH_GATEWAY_SERVICE_TOKEN``.

Exposed surface (kept deliberately small):

- ``GET /v1/internal/approvals/{auth_req_id}``: returns the full binding
  metadata of an approval record so the Gateway can verify that a token's
  ``approval_id`` claim is backed by an actually-approved, still-fresh and
  not-yet-consumed grant that binds the exact user/agent/action/resource.
"""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from .. import errors
from ..config import settings
from ..db.session import get_session
from ..domain.models import ApprovalRequest
from ..domain.schemas import ApprovalBindingView
from ..runtime import ciba

router = APIRouter(prefix="/v1/internal", tags=["internal"])


def require_service_token(x_service_token: str | None = Header(default=None)) -> None:
    """Guard: compare the presented secret in constant time."""
    expected = settings.gateway_service_token
    if not x_service_token or not hmac.compare_digest(x_service_token, expected):
        raise HTTPException(status_code=401, detail=errors.SERVICE_TOKEN_INVALID)


@router.get(
    "/approvals/{auth_req_id}",
    dependencies=[Depends(require_service_token)],
    response_model=ApprovalBindingView,
)
async def get_approval_binding(
    auth_req_id: str,
    session: AsyncSession = Depends(get_session),
) -> ApprovalBindingView:
    """Return approval metadata the Gateway uses for step-up binding checks.

    The Gateway compares each field against the token claims and the
    agent request. We DO NOT return the approval evidence or any signed
    material — only the binding-relevant projection.
    """
    ar = await session.get(ApprovalRequest, auth_req_id)
    if ar is None:
        raise HTTPException(404, errors.APPROVAL_NOT_FOUND)
    ar = await ciba.mark_expired_if_needed(session, ar)
    return ApprovalBindingView(
        auth_req_id=ar.auth_req_id,
        status=ar.status,
        user_id=ar.user_id,
        agent_client_id=ar.agent_client_id,
        action=ar.action,
        resource=ar.resource,
        risk_tier=ar.risk_tier,
        scope=ar.scope,
        expires_at=ar.expires_at.isoformat(),
        decided_at=ar.decided_at.isoformat() if ar.decided_at else None,
        consumed_at=ar.consumed_at.isoformat() if ar.consumed_at else None,
        consumed_by_jti=ar.consumed_by_jti,
        consent_id=ar.consent_id,
    )
