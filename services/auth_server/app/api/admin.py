"""Admin + registry endpoints.

These endpoints are used by bootstrap scripts, the operator CLI and the
mobile simulator's device-pairing flow. They are **not** reachable by the
Gateway or by external agents. Callers must present the shared-secret
``X-Admin-Token`` header that matches ``AUTH_ADMIN_TOKEN``.

This guard is intentionally a shared secret rather than OIDC/SSO: the whole
service runs inside a trusted internal network for the thesis PoC, and the
goal is only to stop accidental public exposure (for example if the Auth
Server port leaks through a reverse proxy) from giving callers the ability
to register agents, patch trust tiers or pair mobile devices.

Notes
-----
* Agent registration returns the freshly generated client secret **once** in
  the response body. It is stored as a bcrypt hash (see ``app.security``).
* ``PATCH /v1/agents/{id}`` with ``is_active=False`` cascades to every
  outstanding ``TokenRecord`` for that agent: ``revoked_at`` is stamped so
  the introspection endpoint returns ``active=False`` immediately. This is
  the runtime kill switch for compromised or retired agents; previously the
  kill switch relied solely on the Gateway-side introspection check, which
  meant already-minted tokens only stopped working once the Gateway next
  introspected them. The cascade makes the revocation authoritative.
"""

from __future__ import annotations

import hmac
import secrets
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id

from .. import errors
from ..config import settings
from ..db.session import get_session
from ..domain.models import Agent, Device, TokenRecord, User
from ..runtime import audit
from ..security import hash_client_secret


def _require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    expected = settings.admin_token
    if not x_admin_token or not hmac.compare_digest(x_admin_token, expected):
        raise HTTPException(status_code=401, detail=errors.ADMIN_TOKEN_INVALID)


router = APIRouter(prefix="/v1", tags=["admin"], dependencies=[Depends(_require_admin_token)])


class UserCreate(BaseModel):
    user_id: str | None = None
    email: str
    kepler_student_id: str | None = None


@router.post("/users", status_code=201)
async def create_user(body: UserCreate, session: AsyncSession = Depends(get_session)):
    existing = await session.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(409, errors.EMAIL_TAKEN)
    user = User(
        user_id=body.user_id or f"user-{uuid.uuid4()}",
        email=body.email,
        kepler_student_id=body.kepler_student_id,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return {
        "user_id": user.user_id,
        "email": user.email,
        "kepler_student_id": user.kepler_student_id,
        "status": user.status,
    }


@router.get("/users/{user_id}")
async def get_user(user_id: str, session: AsyncSession = Depends(get_session)):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, errors.USER_NOT_FOUND)
    return {
        "user_id": u.user_id,
        "email": u.email,
        "kepler_student_id": u.kepler_student_id,
        "status": u.status,
    }


class AgentRegister(BaseModel):
    client_id: str | None = None
    client_name: str
    provider: str | None = None
    version: str | None = None
    model: str | None = None
    allowed_scopes: list[str] = Field(default_factory=list)
    risk_tier_cap: str = "low"
    trust_tier: str = "tier1"


@router.post("/agents", status_code=201)
async def register_agent(body: AgentRegister, session: AsyncSession = Depends(get_session)):
    client_id = body.client_id or f"agent-{uuid.uuid4().hex[:12]}"
    existing = await session.get(Agent, client_id)
    if existing is not None:
        raise HTTPException(409, errors.CLIENT_ID_TAKEN)
    secret = secrets.token_urlsafe(32)
    agent = Agent(
        client_id=client_id,
        client_secret_hash=hash_client_secret(secret),
        client_name=body.client_name,
        provider=body.provider,
        version=body.version,
        model=body.model,
        allowed_scopes=body.allowed_scopes,
        risk_tier_cap=body.risk_tier_cap,
        trust_tier=body.trust_tier,
        is_active=True,
    )
    session.add(agent)
    await session.commit()
    return {
        "client_id": agent.client_id,
        "client_secret": secret,
        "client_name": agent.client_name,
        "allowed_scopes": agent.allowed_scopes,
        "risk_tier_cap": agent.risk_tier_cap,
        "trust_tier": agent.trust_tier,
        "is_active": agent.is_active,
    }


@router.get("/agents/{client_id}")
async def get_agent(client_id: str, session: AsyncSession = Depends(get_session)):
    agent = await session.get(Agent, client_id)
    if not agent:
        raise HTTPException(404, errors.AGENT_NOT_FOUND)
    return {
        "client_id": agent.client_id,
        "client_name": agent.client_name,
        "allowed_scopes": agent.allowed_scopes,
        "risk_tier_cap": agent.risk_tier_cap,
        "trust_tier": agent.trust_tier,
        "is_active": agent.is_active,
        "version": agent.version,
        "model": agent.model,
    }


class AgentUpdate(BaseModel):
    is_active: bool | None = None
    trust_tier: str | None = None
    risk_tier_cap: str | None = None


@router.patch("/agents/{client_id}")
async def update_agent(
    client_id: str, body: AgentUpdate, session: AsyncSession = Depends(get_session)
):
    agent = await session.get(Agent, client_id)
    if not agent:
        raise HTTPException(404, errors.AGENT_NOT_FOUND)

    # Runtime kill switch: when an agent is deactivated we must also stamp
    # revoked_at on every outstanding token it holds. Otherwise introspection
    # still reports ``agent.inactive`` but the token record itself claims to
    # be live, which makes downstream audit reasoning ambiguous.
    cascade_revoked = 0
    deactivating = body.is_active is False and agent.is_active is True

    if body.is_active is not None:
        agent.is_active = body.is_active
    if body.trust_tier is not None:
        agent.trust_tier = body.trust_tier
    if body.risk_tier_cap is not None:
        agent.risk_tier_cap = body.risk_tier_cap

    if deactivating:
        now = datetime.now(UTC)
        res = await session.execute(
            select(TokenRecord).where(
                TokenRecord.agent_client_id == client_id,
                TokenRecord.revoked_at.is_(None),
            )
        )
        for record in res.scalars().all():
            record.revoked_at = now
            cascade_revoked += 1

    await session.commit()

    if deactivating:
        audit.emit(
            EventType.AGENT_DEACTIVATED,
            request_id=get_request_id(),
            actor={"agent_client_id": client_id},
            result="success",
            extra={"cascade_revoked_tokens": cascade_revoked},
        )

    return {"ok": True, "cascade_revoked": cascade_revoked}


class DevicePair(BaseModel):
    user_id: str
    public_key_pem: str
    device_id: str | None = None


@router.post("/users/{user_id}/devices", status_code=201)
async def pair_device(
    user_id: str, body: DevicePair, session: AsyncSession = Depends(get_session)
):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, errors.USER_NOT_FOUND)
    device = Device(
        device_id=body.device_id or f"device-{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        public_key_pem=body.public_key_pem,
        registered_via="admin_pairing",
    )
    session.add(device)
    await session.commit()
    return {
        "device_id": device.device_id,
        "user_id": device.user_id,
        "status": device.status,
    }


@router.get("/users/{user_id}/devices")
async def list_devices(user_id: str, session: AsyncSession = Depends(get_session)):
    res = await session.execute(select(Device).where(Device.user_id == user_id))
    return {
        "items": [
            {"device_id": d.device_id, "status": d.status, "paired_at": d.paired_at.isoformat()}
            for d in res.scalars().all()
        ]
    }
