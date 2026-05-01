"""RFC 7662 token introspection + revocation-aware state.

The response shape is frozen in ``domain.schemas.IntrospectResponse``; see
that module for the rationale. Keep in mind that ``IntrospectResponse`` is
the **only** thing the Gateway's PEP layer is allowed to read — adding
fields here without updating ``pep/introspection_client.py`` creates a
contract drift. The contract tests under ``tests/pdp/test_gateway_contract``
rely on this shape.
"""

from __future__ import annotations

from datetime import UTC, datetime

from authlib.jose import JsonWebToken
from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id

from .. import errors
from .internal import require_service_token
from ..db.session import get_session
from ..domain.models import Agent, Consent, TokenRecord, User
from ..domain.schemas import (
    AgentState,
    ConsentStateView,
    IntrospectResponse,
    RevokeResult,
    SubjectState,
)
from ..runtime import audit, keys

router = APIRouter(prefix="/v1", tags=["introspect"])

_JWT = JsonWebToken(algorithms=["EdDSA"])


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


@router.post("/introspect", response_model=IntrospectResponse)
async def introspect(
    token: str = Form(...),
    _: None = Depends(require_service_token),
    session: AsyncSession = Depends(get_session),
) -> IntrospectResponse:
    try:
        claims = _JWT.decode(token, keys.jwks())
    except Exception:
        return IntrospectResponse(active=False, reason="signature_or_format_invalid")

    jti = claims.get("jti")
    if not jti:
        return IntrospectResponse(active=False, reason="missing_jti")

    record = await session.get(TokenRecord, jti)
    if record is None:
        return IntrospectResponse(active=False, reason="unknown_jti")

    now = datetime.now(UTC)
    reasons: list[str] = []
    active = True

    if record.revoked_at is not None:
        active = False
        reasons.append("token.revoked")
    if _as_utc(record.expires_at) <= now:
        active = False
        reasons.append("token.expired")

    user = await session.get(User, record.user_id)
    subject_state: SubjectState | None = None
    if user is not None:
        subject_state = SubjectState(
            user_id=user.user_id,
            status=user.status,
            kepler_student_id=user.kepler_student_id,
        )

    # Agent state — if the agent has been deactivated by an admin after the
    # token was minted, we must flip ``active`` to False so the Gateway's
    # introspection check immediately rejects it without even reaching PDP.
    # This is the runtime "kill switch" for compromised or retired agents.
    agent = await session.get(Agent, record.agent_client_id)
    agent_state: AgentState | None = None
    if agent is not None:
        agent_state = AgentState(
            client_id=agent.client_id,
            is_active=agent.is_active,
            trust_tier=agent.trust_tier,
            risk_tier_cap=agent.risk_tier_cap,
            version=agent.version,
            model=agent.model,
        )
        if not agent.is_active:
            active = False
            reasons.append("agent.inactive")
    else:
        # Unknown agent for a token we minted ourselves would indicate a
        # data integrity bug; treat as fail-closed.
        active = False
        reasons.append("agent.unknown")

    consent = await session.get(Consent, record.consent_id)
    consent_state: ConsentStateView | None = None
    if consent is not None:
        consent_state = ConsentStateView(
            consent_id=consent.consent_id,
            status=consent.status,
            current_uses=consent.current_uses,
            max_uses=consent.max_uses,
            expires_at=consent.expires_at.isoformat(),
        )
        if consent.status != "active":
            active = False
            reasons.append(f"consent.{consent.status}")
        if _as_utc(consent.expires_at) <= now:
            active = False
            reasons.append("consent.expired")

    audit.emit(
        EventType.TOKEN_INTROSPECTED,
        request_id=get_request_id(),
        actor={"agent_client_id": record.agent_client_id},
        subject={"user_id": record.user_id},
        token_jti=jti,
        consent_id=record.consent_id,
        result="success" if active else "failure",
        reasons=reasons,
    )

    return IntrospectResponse(
        active=active,
        claims=dict(claims),
        subject_state=subject_state,
        agent_state=agent_state,
        consent_state=consent_state,
        reasons=reasons,
    )


@router.post("/revoke", response_model=RevokeResult)
async def revoke(
    token: str = Form(...),
    token_type_hint: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
) -> RevokeResult:
    try:
        claims = _JWT.decode(token, keys.jwks())
    except Exception as err:
        raise HTTPException(400, errors.INVALID_TOKEN) from err
    jti = claims.get("jti")
    if not jti:
        raise HTTPException(400, errors.MISSING_JTI)
    record = await session.get(TokenRecord, jti)
    if record is None:
        # RFC 7009: respond 200 even for unknown tokens.
        return RevokeResult(revoked=False)
    record.revoked_at = datetime.now(UTC)
    await session.commit()

    audit.emit(
        EventType.TOKEN_REVOKED,
        request_id=get_request_id(),
        token_jti=jti,
        actor={"agent_client_id": record.agent_client_id},
        subject={"user_id": record.user_id},
        consent_id=record.consent_id,
        result="success",
    )
    return RevokeResult(revoked=True)
