"""Mobile-session and approval endpoints consumed by the trusted mobile app.

The real mobile client authenticates with a narrow Auth Server session, then
registers a device-bound Ed25519 public key and submits signed approval
decisions. The legacy mobile simulator remains supported for `/decision`
submissions when no Authorization header is present, but only for devices
paired via the admin path.
"""

from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.audit_types import EventType, read_events
from shared.kepler_common.correlation import get_request_id

from .. import errors
from ..config import settings
from ..db.session import get_session
from ..domain.models import Agent, ApprovalRequest, Consent, Device, MobileSession, User
from ..domain.schemas import (
    ApprovalDecisionResult,
    ApprovalDetail,
    ApprovalList,
    ApprovalView,
    MobileActionHistoryItem,
    MobileActionHistoryList,
    MobileDeviceView,
    MobileGrantList,
    MobileGrantView,
    MobileLoginResponse,
    MobileLogoutResult,
)
from ..runtime import audit, catalog, ciba, rate_limits
from ..security import (
    hash_mobile_session_token,
    mobile_session_expiry,
    new_mobile_session_id,
    new_mobile_session_token,
    verify_user_password,
)
from ..services.signature_verifier import verify
from ..services.ciba_orchestrator import ApprovalDecisionConflict
from .internal import require_service_token

router = APIRouter(tags=["mobile"])

_bearer = HTTPBearer(auto_error=False)
_SYSTEM_ID = "kepler"
_SYSTEM_DISPLAY_NAME = "Kepler Ogrenci Bilgi Sistemi"
_ACTION_LABELS = {
    "schedule.read": "Ders programini goruntule",
    "student.info": "Ogrenci bilgilerini goruntule",
    "course.search": "Ders ara",
    "course.add": "Derse kayit ol",
    "course.drop": "Dersi birak",
}


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def _approval_duration_seconds(ar: ApprovalRequest) -> int:
    return max(1, int((_as_utc(ar.expires_at) - _as_utc(ar.created_at)).total_seconds()))


def _resource_summary(resource: dict | None) -> str | None:
    if not resource:
        return None
    labels = {
        "student_id": "Ogrenci",
        "course_id": "CRN",
        "type": "Kaynak",
    }
    parts = []
    for key, value in resource.items():
        label = labels.get(key, key.replace("_", " ").title())
        parts.append(f"{label}: {value}")
    return ", ".join(parts)


def _action_display_name(action: str | None) -> str | None:
    if action is None:
        return None
    return _ACTION_LABELS.get(action, action)


def _binding_message(ar: ApprovalRequest, agent_name: str, action_display_name: str | None) -> str:
    if ar.binding_message:
        return ar.binding_message
    action_text = action_display_name or ar.action or "bir islem"
    resource_summary = _resource_summary(ar.resource)
    suffix = f" Hedef: {resource_summary}." if resource_summary else ""
    return (
        f"{agent_name}, {_SYSTEM_DISPLAY_NAME} uzerinde '{action_text}' islemi icin onay istiyor."
        f" Bu islem temsil etme degil, delegasyon mantigi ile calisir.{suffix}"
    )


def _public_key_pem_from_base64(public_key_b64: str) -> str:
    raw = base64.b64decode(public_key_b64)
    pub = Ed25519PublicKey.from_public_bytes(raw)
    pem = pub.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return pem.decode("utf-8")


def _public_key_b64_from_pem(public_key_pem: str) -> str:
    pub = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
    if not isinstance(pub, Ed25519PublicKey):
        raise ValueError("device public key must be Ed25519")
    raw = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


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
    raise HTTPException(429, "rate_limited", headers={"Retry-After": str(retry_after)})


@dataclass(slots=True)
class MobilePrincipal:
    record: MobileSession
    user: User


async def _resolve_login_user(session: AsyncSession, username: str) -> User | None:
    user = await session.get(User, username)
    if user is not None:
        return user

    res = await session.execute(
        select(User).where(
            (User.kepler_student_id == username) | (User.email == username)
        )
    )
    return res.scalar_one_or_none()


async def _load_mobile_principal(
    credentials: HTTPAuthorizationCredentials | None,
    session: AsyncSession,
) -> MobilePrincipal | None:
    if credentials is None:
        return None
    token_hash = hash_mobile_session_token(credentials.credentials)
    res = await session.execute(
        select(MobileSession).where(MobileSession.session_token_hash == token_hash)
    )
    record = res.scalar_one_or_none()
    if record is None:
        raise HTTPException(401, errors.MOBILE_SESSION_INVALID)

    now = datetime.now(UTC)
    if record.revoked_at is not None:
        raise HTTPException(401, errors.MOBILE_SESSION_REVOKED)
    if _as_utc(record.expires_at) <= now:
        raise HTTPException(401, errors.MOBILE_SESSION_EXPIRED)

    user = await session.get(User, record.user_id)
    if user is None or user.status != "active":
        raise HTTPException(401, errors.MOBILE_SESSION_INVALID)

    record.last_seen_at = now
    await session.commit()
    return MobilePrincipal(record=record, user=user)


async def _require_mobile_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> MobilePrincipal:
    principal = await _load_mobile_principal(credentials, session)
    if principal is None:
        raise HTTPException(401, errors.MOBILE_SESSION_INVALID)
    return principal


async def _maybe_mobile_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> MobilePrincipal | None:
    return await _load_mobile_principal(credentials, session)


async def _to_view(session: AsyncSession, ar: ApprovalRequest) -> ApprovalView:
    agent = await session.get(Agent, ar.agent_client_id)
    spec = catalog.get(ar.action) if ar.action else None
    agent_name = agent.client_name if agent is not None else ar.agent_client_id
    action_display_name = _action_display_name(ar.action)
    return ApprovalView(
        auth_req_id=ar.auth_req_id,
        user_id=ar.user_id,
        agent_client_id=ar.agent_client_id,
        agent_display_name=agent_name,
        agent_model=agent.model if agent is not None else None,
        agent_version=agent.version if agent is not None else None,
        system_id=_SYSTEM_ID,
        system_display_name=_SYSTEM_DISPLAY_NAME,
        scope=list(ar.scope or []),
        requested_scopes=list(ar.scope or []),
        action=ar.action,
        action_display_name=action_display_name,
        action_description=spec.description if spec is not None else None,
        resource=ar.resource,
        resource_summary=_resource_summary(ar.resource),
        risk_tier=ar.risk_tier,
        binding_message=_binding_message(ar, agent_name, action_display_name),
        created_at=_as_utc(ar.created_at).isoformat(),
        expires_at=_as_utc(ar.expires_at).isoformat(),
        duration_seconds=_approval_duration_seconds(ar),
        max_uses=spec.default_max_uses if spec is not None else 1,
    )


def _device_view(device: Device) -> MobileDeviceView:
    return MobileDeviceView(
        device_id=device.device_id,
        user_id=device.user_id,
        status=device.status,
        enrolled_at=_as_utc(device.paired_at).isoformat(),
        public_key_ed25519=_public_key_b64_from_pem(device.public_key_pem),
        platform=device.platform,
        model=device.model,
        app_client_id=device.app_client_id,
        registered_via=device.registered_via,
    )


async def _grant_view(session: AsyncSession, consent: Consent) -> MobileGrantView:
    agent = await session.get(Agent, consent.agent_client_id)
    spec = catalog.get(consent.action) if consent.action else None
    return MobileGrantView(
        consent_id=consent.consent_id,
        user_id=consent.user_id,
        agent_client_id=consent.agent_client_id,
        agent_display_name=agent.client_name if agent is not None else consent.agent_client_id,
        agent_model=agent.model if agent is not None else None,
        agent_version=agent.version if agent is not None else None,
        system_id=_SYSTEM_ID,
        system_display_name=_SYSTEM_DISPLAY_NAME,
        scope=list(consent.scope or []),
        requested_scopes=list(consent.scope or []),
        action=consent.action,
        action_display_name=_action_display_name(consent.action),
        action_description=spec.description if spec is not None else None,
        resource=consent.resource,
        resource_summary=_resource_summary(consent.resource),
        risk_tier=consent.risk_tier_allowed,
        status=consent.status,
        granted_at=_as_utc(consent.granted_at).isoformat(),
        expires_at=_as_utc(consent.expires_at).isoformat(),
        max_uses=consent.max_uses,
        current_uses=consent.current_uses,
        revocable=consent.status == "active",
    )


async def _action_history(
    session: AsyncSession,
    *,
    user_id: str,
    limit: int,
) -> list[MobileActionHistoryItem]:
    gateway_log = Path(settings.audit_log_path) / "gateway.jsonl"
    grouped: dict[str, dict[str, object]] = {}
    for event in read_events(gateway_log):
        if event.subject is None or event.subject.user_id != user_id:
            continue
        if event.event_type not in {
            EventType.ACTION_PERMITTED,
            EventType.KEPLER_RESPONSE,
            EventType.KEPLER_ERROR,
        }:
            continue
        slot = grouped.setdefault(event.request_id, {})
        if event.event_type == EventType.ACTION_PERMITTED:
            slot["permit"] = event
        else:
            slot["final"] = event

    agent_cache: dict[str, Agent | None] = {}
    consent_cache: dict[str, Consent | None] = {}
    items: list[MobileActionHistoryItem] = []
    for request_id, bundle in grouped.items():
        permit = bundle.get("permit")
        final = bundle.get("final")
        if final is None and permit is None:
            continue
        final_event = final or permit
        assert final_event is not None

        consent_id = getattr(permit, "consent_id", None) or getattr(final_event, "consent_id", None)
        if consent_id and consent_id not in consent_cache:
            consent_cache[consent_id] = await session.get(Consent, consent_id)
        consent = consent_cache.get(consent_id) if consent_id else None

        actor = final_event.actor or (permit.actor if permit is not None else None)
        agent_client_id = actor.agent_client_id if actor is not None else "unknown-agent"
        if agent_client_id not in agent_cache:
            agent_cache[agent_client_id] = await session.get(Agent, agent_client_id)
        agent = agent_cache.get(agent_client_id)

        action = final_event.action or (permit.action if permit is not None else None)
        spec = catalog.get(action) if action else None
        resource = consent.resource if consent and consent.resource else final_event.resource
        happened_at = final_event.ts
        result = "success" if final_event.event_type == EventType.KEPLER_RESPONSE else "failure"
        http_status = None
        if isinstance(final_event.extra, dict):
            raw_http_status = final_event.extra.get("http_status")
            if isinstance(raw_http_status, int):
                http_status = raw_http_status

        items.append(
            MobileActionHistoryItem(
                event_id=final_event.event_id,
                request_id=request_id,
                happened_at=happened_at,
                action=action,
                action_display_name=_action_display_name(action),
                action_description=spec.description if spec is not None else None,
                agent_client_id=agent_client_id,
                agent_display_name=agent.client_name if agent is not None else agent_client_id,
                agent_model=agent.model if agent is not None else None,
                agent_version=agent.version if agent is not None else None,
                system_id=_SYSTEM_ID,
                system_display_name=_SYSTEM_DISPLAY_NAME,
                resource=resource,
                resource_summary=_resource_summary(resource),
                result=result,
                http_status=http_status,
                consent_id=consent_id,
                grant_status=consent.status if consent is not None else None,
                grant_granted_at=_as_utc(consent.granted_at).isoformat() if consent is not None else None,
                grant_expires_at=_as_utc(consent.expires_at).isoformat() if consent is not None else None,
                grant_max_uses=consent.max_uses if consent is not None else None,
                grant_current_uses=consent.current_uses if consent is not None else None,
                token_jti_prefix=(permit.token_jti if permit is not None else final_event.token_jti),
                reasons=list(permit.reasons if permit is not None else final_event.reasons),
            )
        )

    items.sort(key=lambda item: item.happened_at, reverse=True)
    return items[:limit]


class MobileLoginBody(BaseModel):
    username: str
    password: str


class MobileRegisterDeviceBody(BaseModel):
    device_id: str
    public_key_ed25519: str
    user_id: str
    enrolled_at: str | None = None
    platform: str | None = None
    model: str | None = None
    app_client_id: str | None = None


class DecisionBody(BaseModel):
    device_id: str
    decision: str  # approve | deny
    ts: str
    signature: str
    signature_alg: str = "Ed25519"


@router.post("/v1/mobile/login", response_model=MobileLoginResponse)
async def mobile_login(
    body: MobileLoginBody,
    session: AsyncSession = Depends(get_session),
    x_app_client_id: str | None = Header(default=None),
) -> MobileLoginResponse:
    username = body.username.strip()
    _enforce_rate_limit(
        key=f"mobile_login:{username}",
        limit=settings.mobile_login_rate_limit_per_user,
        window_seconds=settings.mobile_login_rate_limit_window_seconds,
        action="mobile_login",
    )
    user = await _resolve_login_user(session, username)
    if user is None or user.status != "active":
        audit.emit(
            EventType.MOBILE_LOGIN_FAILED,
            request_id=get_request_id(),
            result="failure",
            error_code=errors.MOBILE_INVALID_CREDENTIALS,
            extra={"username": username},
        )
        raise HTTPException(401, errors.MOBILE_INVALID_CREDENTIALS)
    if not verify_user_password(body.password, user.mobile_password_hash):
        audit.emit(
            EventType.MOBILE_LOGIN_FAILED,
            request_id=get_request_id(),
            subject={"user_id": user.user_id},
            result="failure",
            error_code=errors.MOBILE_INVALID_CREDENTIALS,
            extra={"username": username},
        )
        raise HTTPException(401, errors.MOBILE_INVALID_CREDENTIALS)

    issued_at = datetime.now(UTC)
    token = new_mobile_session_token()
    record = MobileSession(
        session_id=new_mobile_session_id(),
        user_id=user.user_id,
        session_token_hash=hash_mobile_session_token(token),
        app_client_id=x_app_client_id,
        issued_at=issued_at,
        expires_at=mobile_session_expiry(settings.mobile_session_ttl),
        last_seen_at=issued_at,
    )
    session.add(record)
    await session.commit()
    audit.emit(
        EventType.MOBILE_LOGIN_SUCCESS,
        request_id=get_request_id(),
        subject={"user_id": user.user_id},
        result="success",
        extra={"session_id": record.session_id, "app_client_id": x_app_client_id},
    )
    return MobileLoginResponse(
        user_id=user.user_id,
        username=user.kepler_student_id or username,
        display_name=user.display_name,
        session_token=token,
        issued_at=_as_utc(record.issued_at).isoformat(),
        expires_at=_as_utc(record.expires_at).isoformat(),
    )


@router.post("/v1/mobile/logout", response_model=MobileLogoutResult)
async def mobile_logout(
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> MobileLogoutResult:
    principal.record.revoked_at = datetime.now(UTC)
    await session.commit()
    audit.emit(
        EventType.MOBILE_LOGOUT,
        request_id=get_request_id(),
        subject={"user_id": principal.user.user_id},
        result="success",
        extra={"session_id": principal.record.session_id},
    )
    return MobileLogoutResult(status="ok")


@router.post("/v1/mobile/register-device", response_model=MobileDeviceView)
async def mobile_register_device(
    body: MobileRegisterDeviceBody,
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
    x_app_client_id: str | None = Header(default=None),
) -> MobileDeviceView:
    if body.user_id != principal.user.user_id:
        raise HTTPException(403, errors.DEVICE_NOT_BOUND)

    public_key_pem = _public_key_pem_from_base64(body.public_key_ed25519)
    device = await session.get(Device, body.device_id)
    if device is None:
        device = Device(
            device_id=body.device_id,
            user_id=principal.user.user_id,
            public_key_pem=public_key_pem,
            status="active",
            platform=body.platform,
            model=body.model,
            app_client_id=body.app_client_id or x_app_client_id,
            registered_via="mobile_login",
        )
        session.add(device)
    else:
        if device.user_id != principal.user.user_id:
            raise HTTPException(403, errors.DEVICE_NOT_BOUND)
        device.public_key_pem = public_key_pem
        device.status = "active"
        device.platform = body.platform
        device.model = body.model
        device.app_client_id = body.app_client_id or x_app_client_id
        device.registered_via = "mobile_login"
        device.last_seen = datetime.now(UTC)
    await session.commit()
    await session.refresh(device)
    audit.emit(
        EventType.DEVICE_REGISTERED,
        request_id=get_request_id(),
        subject={"user_id": principal.user.user_id},
        result="success",
        extra={
            "device_id": device.device_id,
            "platform": device.platform,
            "model": device.model,
            "registered_via": device.registered_via,
        },
    )
    return _device_view(device)


@router.delete("/v1/mobile/devices/{device_id}", response_model=MobileLogoutResult)
async def mobile_revoke_device(
    device_id: str,
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> MobileLogoutResult:
    device = await session.get(Device, device_id)
    if device is None or device.user_id != principal.user.user_id:
        raise HTTPException(404, errors.DEVICE_NOT_BOUND)
    device.status = "revoked"
    await session.commit()
    audit.emit(
        EventType.DEVICE_REVOKED,
        request_id=get_request_id(),
        subject={"user_id": principal.user.user_id},
        result="success",
        extra={"device_id": device.device_id},
    )
    return MobileLogoutResult(status="ok")


@router.get("/v1/mobile/inbox", response_model=ApprovalList)
async def mobile_inbox(
    wait: int = Query(default=0, ge=0, le=60),
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> ApprovalList:
    deadline = datetime.now(UTC).timestamp() + wait
    items = await ciba.list_pending_for_user(session, principal.user.user_id)
    while not items and wait > 0 and datetime.now(UTC).timestamp() < deadline:
        await asyncio.sleep(2)
        items = await ciba.list_pending_for_user(session, principal.user.user_id)
    items = sorted(items, key=lambda item: _as_utc(item.created_at), reverse=True)
    return ApprovalList(items=[await _to_view(session, ar) for ar in items])


@router.get("/v1/mobile/grants", response_model=MobileGrantList)
async def mobile_active_grants(
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> MobileGrantList:
    now = datetime.now(UTC)
    res = await session.execute(
        select(Consent)
        .where(Consent.user_id == principal.user.user_id)
        .where(Consent.status == "active")
        .where(Consent.expires_at > now)
        .order_by(Consent.granted_at.desc())
    )
    consents = res.scalars().all()
    return MobileGrantList(items=[await _grant_view(session, consent) for consent in consents])


@router.post("/v1/mobile/grants/{consent_id}/revoke", response_model=MobileLogoutResult)
async def mobile_revoke_grant(
    consent_id: str,
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> MobileLogoutResult:
    consent = await session.get(Consent, consent_id)
    if consent is None or consent.user_id != principal.user.user_id:
        raise HTTPException(404, errors.CONSENT_NOT_FOUND)
    consent.status = "revoked"
    await session.commit()
    audit.emit(
        EventType.CONSENT_REVOKED,
        request_id=get_request_id(),
        subject={"user_id": consent.user_id},
        actor={"agent_client_id": consent.agent_client_id},
        consent_id=consent.consent_id,
        result="success",
        extra={"revoked_via": "mobile_app"},
    )
    return MobileLogoutResult(status="ok")


@router.get("/v1/mobile/history", response_model=MobileActionHistoryList)
async def mobile_action_history(
    limit: int = Query(default=100, ge=1, le=500),
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> MobileActionHistoryList:
    return MobileActionHistoryList(
        items=await _action_history(session, user_id=principal.user.user_id, limit=limit)
    )


@router.get(
    "/v1/approvals/pending",
    response_model=ApprovalList,
    dependencies=[Depends(require_service_token)],
)
async def pending_for_user(
    user_id: str,
    session: AsyncSession = Depends(get_session),
) -> ApprovalList:
    items = await ciba.list_pending_for_user(session, user_id)
    items = sorted(items, key=lambda item: _as_utc(item.created_at), reverse=True)
    return ApprovalList(items=[await _to_view(session, ar) for ar in items])


@router.get("/v1/approvals/{auth_req_id}", response_model=ApprovalDetail)
async def get_approval(
    auth_req_id: str,
    principal: MobilePrincipal = Depends(_require_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> ApprovalDetail:
    ar = await session.get(ApprovalRequest, auth_req_id)
    if not ar or ar.user_id != principal.user.user_id:
        raise HTTPException(404, errors.APPROVAL_NOT_FOUND)
    ar = await ciba.mark_expired_if_needed(session, ar)
    view = await _to_view(session, ar)
    return ApprovalDetail(**view.model_dump(), status=ar.status)


@router.post("/v1/approvals/{auth_req_id}/decision", response_model=ApprovalDecisionResult)
async def post_decision(
    auth_req_id: str,
    body: DecisionBody,
    principal: MobilePrincipal | None = Depends(_maybe_mobile_principal),
    session: AsyncSession = Depends(get_session),
) -> ApprovalDecisionResult:
    _enforce_rate_limit(
        key=f"mobile_decision:{body.device_id}",
        limit=settings.mobile_decision_rate_limit_per_device,
        window_seconds=settings.mobile_decision_rate_limit_window_seconds,
        action="mobile_decision",
    )
    if body.decision not in ("approve", "deny"):
        raise HTTPException(400, errors.INVALID_DECISION)

    ar = await session.get(ApprovalRequest, auth_req_id)
    if not ar:
        raise HTTPException(404, errors.APPROVAL_NOT_FOUND)
    ar = await ciba.mark_expired_if_needed(session, ar)
    if ar.status == "expired":
        raise HTTPException(410, errors.EXPIRED_TOKEN)
    if ar.status != "pending":
        raise HTTPException(409, f"{errors.APPROVAL_NOT_PENDING}:{ar.status}")

    if principal is not None and principal.user.user_id != ar.user_id:
        raise HTTPException(404, errors.APPROVAL_NOT_FOUND)

    device = await session.get(Device, body.device_id)
    if not device or device.user_id != ar.user_id:
        raise HTTPException(403, errors.DEVICE_NOT_BOUND)
    if device.status != "active":
        raise HTTPException(403, errors.DEVICE_INACTIVE)

    if principal is None:
        if device.registered_via != "admin_pairing":
            raise HTTPException(401, errors.MOBILE_SESSION_INVALID)
    elif device.user_id != principal.user.user_id:
        raise HTTPException(403, errors.DEVICE_NOT_BOUND)

    ok = verify(
        public_key_pem=device.public_key_pem,
        device_id=body.device_id,
        auth_req_id=auth_req_id,
        decision=body.decision,
        ts=body.ts,
        signature_b64u=body.signature,
    )
    if not ok:
        raise HTTPException(400, errors.BAD_SIGNATURE)

    device.last_seen = datetime.now(UTC)
    evidence = {
        "device_id": body.device_id,
        "auth_req_id": auth_req_id,
        "decision": body.decision,
        "ts": body.ts,
        "signature": body.signature,
        "signature_alg": body.signature_alg,
        "decision_channel": "mobile_session" if principal is not None else "mobile_simulator",
    }
    try:
        ar = await ciba.apply_decision(session, ar, decision=body.decision, evidence=evidence)
    except ApprovalDecisionConflict as err:
        raise HTTPException(409, f"{errors.APPROVAL_NOT_PENDING}:{err}") from err

    audit.emit(
        (
            EventType.APPROVAL_APPROVED
            if body.decision == "approve"
            else EventType.APPROVAL_DENIED
        ),
        request_id=get_request_id(),
        subject={"user_id": ar.user_id},
        actor={"agent_client_id": ar.agent_client_id},
        extra={
            "auth_req_id": auth_req_id,
            "device_id": body.device_id,
            "signature_alg": body.signature_alg,
            "decision_channel": evidence["decision_channel"],
            "ts": body.ts,
            "signature": body.signature,
        },
        result="success",
    )

    return ApprovalDecisionResult(status=ar.status)
