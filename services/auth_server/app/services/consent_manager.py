"""Consent lifecycle: create, consume (atomic), revoke."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import Consent


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class ConsentNotFound(Exception):
    pass


class ConsentExhausted(Exception):
    pass


class ConsentManager:
    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        agent_client_id: str,
        scope: list[str],
        risk_tier: str,
        ttl_seconds: int,
        max_uses: int,
        action: str | None = None,
        resource: dict | None = None,
        approval_evidence: dict | None = None,
        commit: bool = True,
    ) -> Consent:
        now = datetime.now(UTC)
        consent = Consent(
            consent_id=f"consent-{uuid.uuid4()}",
            user_id=user_id,
            agent_client_id=agent_client_id,
            scope=scope,
            action=action,
            resource=resource,
            risk_tier_allowed=risk_tier,
            status="active",
            granted_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
            max_uses=max_uses,
            current_uses=0,
            approval_evidence=approval_evidence,
        )
        session.add(consent)
        if commit:
            await session.commit()
            await session.refresh(consent)
        return consent

    async def get(self, session: AsyncSession, consent_id: str) -> Consent:
        row = await session.get(Consent, consent_id)
        if not row:
            raise ConsentNotFound(consent_id)
        return row

    async def consume(self, session: AsyncSession, consent_id: str, amount: int = 1) -> Consent:
        now = datetime.now(UTC)
        stmt = (
            update(Consent)
            .where(
                Consent.consent_id == consent_id,
                Consent.status == "active",
                Consent.expires_at > now,
                Consent.current_uses + amount <= Consent.max_uses,
            )
            .values(
                current_uses=Consent.current_uses + amount,
                status=case(
                    (Consent.current_uses + amount >= Consent.max_uses, "exhausted"),
                    else_="active",
                ),
            )
            .returning(Consent)
        )
        result = await session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is not None:
            await session.commit()
            return row

        row = await self.get(session, consent_id)
        if row.status != "active":
            raise ConsentExhausted(f"consent-not-active:{row.status}")
        if _as_utc(row.expires_at) <= now:
            row.status = "expired"
            await session.commit()
            raise ConsentExhausted("consent-expired")
        if row.current_uses + amount > row.max_uses:
            row.status = "exhausted"
            await session.commit()
            raise ConsentExhausted("consent-exhausted")
        raise ConsentExhausted("consent-consume-race")

    async def revoke(self, session: AsyncSession, consent_id: str) -> Consent:
        row = await self.get(session, consent_id)
        row.status = "revoked"
        await session.commit()
        await session.refresh(row)
        return row

    async def list_for_user(self, session: AsyncSession, user_id: str) -> list[Consent]:
        res = await session.execute(select(Consent).where(Consent.user_id == user_id))
        return list(res.scalars().all())
