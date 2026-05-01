from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.session import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    kepler_student_id: Mapped[str | None] = mapped_column(String, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    mobile_password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Agent(Base):
    __tablename__ = "agents"

    client_id: Mapped[str] = mapped_column(String, primary_key=True)
    client_secret_hash: Mapped[str] = mapped_column(String, nullable=False)
    client_name: Mapped[str] = mapped_column(String, nullable=False)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    allowed_scopes: Mapped[list] = mapped_column(JSON, default=list)
    risk_tier_cap: Mapped[str] = mapped_column(String, default="low")  # low | high
    trust_tier: Mapped[str] = mapped_column(String, default="tier1")
    is_active: Mapped[bool] = mapped_column(default=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Device(Base):
    __tablename__ = "devices"

    device_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    public_key_pem: Mapped[str] = mapped_column(Text, nullable=False)
    paired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String, default="active")
    platform: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    app_client_id: Mapped[str | None] = mapped_column(String, nullable=True)
    registered_via: Mapped[str] = mapped_column(String, default="admin_pairing")


class MobileSession(Base):
    __tablename__ = "mobile_sessions"

    session_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    session_token_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    app_client_id: Mapped[str | None] = mapped_column(String, nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    auth_req_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    agent_client_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    scope: Mapped[list] = mapped_column(JSON, default=list)
    action: Mapped[str | None] = mapped_column(String, nullable=True)
    resource: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    binding_message: Mapped[str | None] = mapped_column(String, nullable=True)
    risk_tier: Mapped[str] = mapped_column(String, default="low")
    status: Mapped[str] = mapped_column(String, default="pending")  # pending/approved/denied/expired
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    consent_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # Single-use guard: once /v1/authz/token mints a JWT from this approval,
    # consumed_at is stamped. A second exchange attempt must fail. The
    # Gateway also reads this field in step-up lookups to enforce that a
    # freshly-minted token is actually still "single-use fresh".
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_by_jti: Mapped[str | None] = mapped_column(String, nullable=True)


class Consent(Base):
    __tablename__ = "consents"

    consent_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    agent_client_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    scope: Mapped[list] = mapped_column(JSON, default=list)
    action: Mapped[str | None] = mapped_column(String, nullable=True)
    resource: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risk_tier_allowed: Mapped[str] = mapped_column(String, default="low")
    status: Mapped[str] = mapped_column(String, default="active")
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    current_uses: Mapped[int] = mapped_column(Integer, default=0)
    approval_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class TokenRecord(Base):
    __tablename__ = "tokens"

    jti: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    agent_client_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    consent_id: Mapped[str] = mapped_column(String, index=True, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String, default="low")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    action: Mapped[str | None] = mapped_column(String, nullable=True)
    resource: Mapped[dict | None] = mapped_column(JSON, nullable=True)
