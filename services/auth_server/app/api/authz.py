"""CIBA-style authorization endpoints for agents.

POST /v1/authz/ciba  — agent initiates approval request.
POST /v1/authz/token — agent polls / exchanges auth_req_id for an access token.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id
from shared.kepler_common.dpop import DPoPValidationError, verify_proof

from .. import errors
from ..config import settings
from ..db.session import get_session
from ..domain.models import Agent, ApprovalRequest, User
from ..runtime import audit, catalog, ciba, consent_manager, dpop_replay, rate_limits, token_minter
from ..security import verify_client_secret
from ..services.ciba_orchestrator import ApprovalDecisionConflict
from ..services.mobile_push import push_approval_request

router = APIRouter(prefix="/v1/authz", tags=["authz"])


def _enforce_rate_limit(*, key: str, limit: int, window_seconds: int, action: str) -> None:
    retry_after = rate_limits.hit(key=key, limit=limit, window_seconds=window_seconds)
    if retry_after is None:
        return
    audit.emit(
        EventType.RATE_LIMIT_EXCEEDED,
        request_id=get_request_id(),
        result="failure",
        error_code="rate_limited",
        extra={
            "bucket": key,
            "action": action,
            "limit": limit,
            "window_seconds": window_seconds,
            "retry_after": retry_after,
        },
    )
    raise HTTPException(
        status_code=429,
        detail="rate_limited",
        headers={"Retry-After": str(retry_after)},
    )


def _fail_envelope(*, status: int, detail: str, client_id: str, user_hint: str, action: str | None, resource: dict | None) -> None:
    audit.emit(
        EventType.ENVELOPE_CHECK_FAILED,
        request_id=get_request_id(),
        actor={"agent_client_id": client_id},
        action=action,
        resource=resource,
        result="failure",
        error_code=detail,
        extra={"user_hint": user_hint},
    )
    raise HTTPException(status, detail)


class CIBARequest(BaseModel):
    client_id: str
    client_secret: str
    user_hint: str = Field(description="user_id or email identifying the target end user.")
    scope: str = Field(description="Space-separated scopes.")
    action: str | None = None
    resource: dict | None = None
    binding_message: str | None = None


class CIBAResponse(BaseModel):
    auth_req_id: str
    expires_in: int
    interval: int = 2


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str
    auth_req_id: str
    grant_type: str = "urn:openid:params:grant-type:ciba"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    consent_id: str
    risk_tier: str


async def _authenticate_client(
    session: AsyncSession, client_id: str, client_secret: str
) -> Agent:
    agent = await session.get(Agent, client_id)
    # Agent presence, active status, and secret correctness all yield the
    # same generic ``invalid_client`` so a caller cannot enumerate valid
    # client_ids.
    if not agent or not agent.is_active:
        raise HTTPException(401, errors.INVALID_CLIENT)
    if not verify_client_secret(client_secret, agent.client_secret_hash):
        raise HTTPException(401, errors.INVALID_CLIENT)
    return agent


async def _resolve_user(session: AsyncSession, user_hint: str) -> User:
    user = await session.get(User, user_hint)
    if user:
        return user
    from sqlalchemy import select
    res = await session.execute(select(User).where(User.email == user_hint))
    user = res.scalar_one_or_none()
    if not user:
        raise HTTPException(400, errors.UNKNOWN_USER)
    return user


@router.post("/ciba", response_model=CIBAResponse)
async def ciba_initiate(body: CIBARequest, session: AsyncSession = Depends(get_session)):
    _enforce_rate_limit(
        key=f"ciba:{body.client_id}:{body.user_hint}",
        limit=settings.ciba_rate_limit_per_pair,
        window_seconds=settings.ciba_rate_limit_window_seconds,
        action="ciba_initiate",
    )
    agent = await _authenticate_client(session, body.client_id, body.client_secret)
    user = await _resolve_user(session, body.user_hint)

    scopes = [s for s in body.scope.split() if s]
    if not scopes:
        _fail_envelope(
            status=400,
            detail=errors.INVALID_SCOPE,
            client_id=body.client_id,
            user_hint=body.user_hint,
            action=body.action,
            resource=body.resource,
        )
    for s in scopes:
        if s not in agent.allowed_scopes:
            _fail_envelope(
                status=400,
                detail=f"{errors.SCOPE_NOT_ALLOWED}:{s}",
                client_id=body.client_id,
                user_hint=body.user_hint,
                action=body.action,
                resource=body.resource,
            )

    risk_tier = "low"
    if body.action is not None:
        spec = catalog.get(body.action)
        if spec is None:
            _fail_envelope(
                status=400,
                detail=f"{errors.UNKNOWN_ACTION}:{body.action}",
                client_id=body.client_id,
                user_hint=body.user_hint,
                action=body.action,
                resource=body.resource,
            )
        risk_tier = spec.risk_tier
        if spec.requires_action_binding and not body.resource:
            _fail_envelope(
                status=400,
                detail=errors.RESOURCE_REQUIRED,
                client_id=body.client_id,
                user_hint=body.user_hint,
                action=body.action,
                resource=body.resource,
            )
        if risk_tier == "high" and agent.risk_tier_cap != "high":
            _fail_envelope(
                status=403,
                detail=errors.AGENT_NOT_ALLOWED_HIGH_RISK,
                client_id=body.client_id,
                user_hint=body.user_hint,
                action=body.action,
                resource=body.resource,
            )

    ar = await ciba.create(
        session,
        user_id=user.user_id,
        agent_client_id=agent.client_id,
        scope=scopes,
        action=body.action,
        resource=body.resource,
        risk_tier=risk_tier,
        binding_message=body.binding_message,
    )

    audit.emit(
        EventType.CIBA_INITIATED,
        request_id=get_request_id(),
        actor={"agent_client_id": agent.client_id, "agent_version": agent.version,
               "agent_model": agent.model},
        subject={"user_id": user.user_id},
        action=body.action,
        resource=body.resource,
        extra={"auth_req_id": ar.auth_req_id, "scope": scopes, "risk_tier": risk_tier},
        result="pending",
    )

    if settings.auto_approve:
        try:
            ar = await ciba.apply_decision(
                session, ar, decision="approve",
                evidence={"auto_approved": True, "ts": ar.created_at.isoformat()},
            )
        except ApprovalDecisionConflict:
            ar = await ciba.get(session, ar.auth_req_id)
        audit.emit(
            EventType.APPROVAL_APPROVED,
            request_id=get_request_id(),
            subject={"user_id": user.user_id},
            actor={"agent_client_id": agent.client_id},
            extra={"auth_req_id": ar.auth_req_id, "auto": True},
            result="success",
        )
    else:
        await push_approval_request(
            settings.mobile_push_webhook_url,
            auth_req_id=ar.auth_req_id,
            user_id=user.user_id,
            agent_client_id=agent.client_id,
            scope=scopes,
            action=body.action,
            resource=body.resource,
            risk_tier=risk_tier,
            binding_message=body.binding_message,
        )

    return CIBAResponse(
        auth_req_id=ar.auth_req_id,
        expires_in=settings.approval_request_ttl,
    )


@router.post("/token")
async def token_exchange(
    body: TokenRequest,
    request: Request,
    dpop: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
):
    _enforce_rate_limit(
        key=f"token:{body.client_id}:{body.auth_req_id}",
        limit=settings.token_rate_limit_per_auth_req,
        window_seconds=settings.token_rate_limit_window_seconds,
        action="token_exchange",
    )
    agent = await _authenticate_client(session, body.client_id, body.client_secret)
    ar = await session.get(ApprovalRequest, body.auth_req_id)
    if not ar:
        raise HTTPException(400, errors.INVALID_GRANT)
    if ar.agent_client_id != agent.client_id:
        raise HTTPException(400, errors.INVALID_GRANT)

    ar = await ciba.mark_expired_if_needed(session, ar)

    if ar.status == "pending":
        raise HTTPException(400, errors.AUTHORIZATION_PENDING)
    if ar.status == "denied":
        raise HTTPException(400, errors.ACCESS_DENIED)
    if ar.status == "expired":
        raise HTTPException(400, errors.EXPIRED_TOKEN)
    if ar.consumed_at is not None:
        # Single-use approval; the agent already exchanged this grant once.
        # Any retry must start a fresh CIBA — we never mint a second JWT
        # from the same approval, even for the same agent.
        raise HTTPException(400, errors.APPROVAL_ALREADY_CONSUMED)

    cnf: dict | None = None
    if ar.risk_tier == "high":
        if not dpop:
            raise HTTPException(401, "dpop.required")
        try:
            proof = verify_proof(
                dpop,
                htm=request.method,
                htu=str(request.url),
                max_age_seconds=settings.dpop_proof_max_age_seconds,
                replay_store=dpop_replay,
            )
        except DPoPValidationError as err:
            raise HTTPException(401, err.reason_code) from err
        cnf = {"jkt": proof.jkt}

    from datetime import UTC, datetime

    from ..domain.models import ApprovalRequest as ApprovalRequestModel, Consent, TokenRecord

    # Atomically claim the approval before creating a token so two concurrent
    # exchanges cannot mint two JWTs from the same approved record.
    provisional_jti = str(uuid.uuid4())
    claim_now = datetime.now(UTC)
    claim_stmt = (
        update(ApprovalRequestModel)
        .where(
            ApprovalRequestModel.auth_req_id == ar.auth_req_id,
            ApprovalRequestModel.status == "approved",
            ApprovalRequestModel.consumed_at.is_(None),
        )
        .values(consumed_at=claim_now, consumed_by_jti=provisional_jti)
    )
    claim_result = await session.execute(claim_stmt)
    if claim_result.rowcount != 1:
        await session.rollback()
        latest = await session.get(ApprovalRequestModel, body.auth_req_id)
        if latest is not None and latest.consumed_at is not None:
            raise HTTPException(400, errors.APPROVAL_ALREADY_CONSUMED)
        raise HTTPException(400, errors.INVALID_GRANT)

    try:
        # approved — mint token (one token per approval)
        if ar.consent_id:
            consent = await session.get(Consent, ar.consent_id)
            assert consent is not None
        else:
            spec = catalog.get(ar.action) if ar.action else None
            ttl = spec.default_ttl_seconds if spec else settings.default_token_ttl
            max_uses = spec.default_max_uses if spec else 50
            consent = await consent_manager.create(
                session,
                user_id=ar.user_id,
                agent_client_id=ar.agent_client_id,
                scope=ar.scope,
                risk_tier=ar.risk_tier,
                ttl_seconds=ttl,
                max_uses=max_uses,
                action=ar.action,
                resource=ar.resource,
                approval_evidence=ar.approval_evidence,
                commit=False,
            )
            ar.consent_id = consent.consent_id
            audit.emit(
                EventType.CONSENT_CREATED,
                request_id=get_request_id(),
                actor={"agent_client_id": agent.client_id},
                subject={"user_id": ar.user_id},
                consent_id=consent.consent_id,
                action=ar.action,
                resource=ar.resource,
                result="success",
            )

        def _as_utc(dt):
            from datetime import UTC
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)

        ttl_remaining = int((_as_utc(consent.expires_at) - _as_utc(ar.created_at)).total_seconds())
        mint = token_minter.mint(
            user_id=ar.user_id,
            agent=agent,
            consent=consent,
            risk_tier=ar.risk_tier,
            scope_list=ar.scope,
            ttl_seconds=max(60, ttl_remaining),
            max_uses=consent.max_uses,
            action=ar.action,
            resource=ar.resource,
            approval_id=ar.auth_req_id,
            jti=provisional_jti,
            cnf=cnf,
        )

        record = TokenRecord(
            jti=mint.payload.jti,
            user_id=ar.user_id,
            agent_client_id=agent.client_id,
            consent_id=consent.consent_id,
            risk_tier=ar.risk_tier,
            issued_at=datetime.now(UTC),
            expires_at=datetime.fromtimestamp(mint.payload.exp, tz=UTC),
            action=ar.action,
            resource=ar.resource,
        )
        session.add(record)
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    audit.emit(
        EventType.TOKEN_ISSUED,
        request_id=get_request_id(),
        actor={"agent_client_id": agent.client_id, "agent_version": agent.version,
               "agent_model": agent.model},
        subject={"user_id": ar.user_id},
        token_jti=mint.payload.jti,
        consent_id=consent.consent_id,
        action=ar.action,
        resource=ar.resource,
        result="success",
        extra={"risk_tier": ar.risk_tier, "max_uses": consent.max_uses},
    )

    return TokenResponse(
        access_token=mint.jwt,
        expires_in=max(60, ttl_remaining),
        consent_id=consent.consent_id,
        risk_tier=ar.risk_tier,
    )
