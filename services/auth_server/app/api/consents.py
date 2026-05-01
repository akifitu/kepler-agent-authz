"""Consent read + consume endpoints.

The Gateway calls /consume as a PDP-emitted obligation after a successful
downstream Kepler call. The PDP calls /{id} read-only during policy
evaluation.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id

from .. import errors
from .internal import require_service_token
from ..db.session import get_session
from ..domain.schemas import ConsentRevokeResult, ConsentStateCounter, ConsentView
from ..runtime import audit, consent_manager
from ..services.consent_manager import ConsentExhausted, ConsentNotFound

router = APIRouter(prefix="/v1/consents", tags=["consents"])


@router.get(
    "/{consent_id}",
    response_model=ConsentView,
    dependencies=[Depends(require_service_token)],
)
async def get_consent(
    consent_id: str, session: AsyncSession = Depends(get_session)
) -> ConsentView:
    try:
        c = await consent_manager.get(session, consent_id)
    except ConsentNotFound as err:
        raise HTTPException(404, errors.CONSENT_NOT_FOUND) from err
    return ConsentView(
        consent_id=c.consent_id,
        user_id=c.user_id,
        agent_client_id=c.agent_client_id,
        scope=c.scope,
        action=c.action,
        resource=c.resource,
        risk_tier_allowed=c.risk_tier_allowed,
        status=c.status,
        granted_at=c.granted_at.isoformat(),
        expires_at=c.expires_at.isoformat(),
        max_uses=c.max_uses,
        current_uses=c.current_uses,
    )


class ConsumeBody(BaseModel):
    amount: int = 1


@router.post(
    "/{consent_id}/consume",
    response_model=ConsentStateCounter,
    dependencies=[Depends(require_service_token)],
)
async def consume_consent(
    consent_id: str,
    body: ConsumeBody,
    session: AsyncSession = Depends(get_session),
) -> ConsentStateCounter:
    try:
        c = await consent_manager.consume(session, consent_id, body.amount)
    except ConsentNotFound as err:
        raise HTTPException(404, errors.CONSENT_NOT_FOUND) from err
    except ConsentExhausted as err:
        raise HTTPException(409, errors.CONSENT_EXHAUSTED) from err

    audit.emit(
        EventType.CONSENT_CONSUMED,
        request_id=get_request_id(),
        actor={"agent_client_id": c.agent_client_id},
        subject={"user_id": c.user_id},
        consent_id=c.consent_id,
        result="success",
        extra={"current_uses": c.current_uses, "max_uses": c.max_uses, "status": c.status},
    )
    if c.status == "exhausted":
        audit.emit(
            EventType.CONSENT_EXHAUSTED,
            request_id=get_request_id(),
            actor={"agent_client_id": c.agent_client_id},
            subject={"user_id": c.user_id},
            consent_id=c.consent_id,
            result="success",
        )
    return ConsentStateCounter(
        current_uses=c.current_uses, max_uses=c.max_uses, status=c.status
    )


@router.post(
    "/{consent_id}/revoke",
    response_model=ConsentRevokeResult,
    dependencies=[Depends(require_service_token)],
)
async def revoke_consent(
    consent_id: str, session: AsyncSession = Depends(get_session)
) -> ConsentRevokeResult:
    try:
        c = await consent_manager.revoke(session, consent_id)
    except ConsentNotFound as err:
        raise HTTPException(404, errors.CONSENT_NOT_FOUND) from err

    audit.emit(
        EventType.CONSENT_REVOKED,
        request_id=get_request_id(),
        subject={"user_id": c.user_id},
        actor={"agent_client_id": c.agent_client_id},
        consent_id=c.consent_id,
        result="success",
    )
    return ConsentRevokeResult(status=c.status)
