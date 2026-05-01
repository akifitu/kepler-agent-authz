"""ApprovalRequest state machine + entry points for agent (create, poll) and
mobile (fetch, decide). This is the heart of the CIBA-style approval flow.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import ApprovalRequest


def _as_utc(dt: datetime) -> datetime:
    """SQLite drops tzinfo on round-trip; treat naive values as UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class ApprovalRequestNotFound(Exception):
    pass


class ApprovalDecisionConflict(Exception):
    pass


class CIBAOrchestrator:
    def __init__(self, approval_ttl_seconds: int):
        self.approval_ttl = approval_ttl_seconds

    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        agent_client_id: str,
        scope: list[str],
        action: str | None,
        resource: dict | None,
        risk_tier: str,
        binding_message: str | None,
    ) -> ApprovalRequest:
        now = datetime.now(UTC)
        ar = ApprovalRequest(
            auth_req_id=str(uuid.uuid4()),
            user_id=user_id,
            agent_client_id=agent_client_id,
            scope=scope,
            action=action,
            resource=resource,
            binding_message=binding_message,
            risk_tier=risk_tier,
            status="pending",
            created_at=now,
            expires_at=now + timedelta(seconds=self.approval_ttl),
        )
        session.add(ar)
        await session.commit()
        await session.refresh(ar)
        return ar

    async def get(self, session: AsyncSession, auth_req_id: str) -> ApprovalRequest:
        row = await session.get(ApprovalRequest, auth_req_id)
        if not row:
            raise ApprovalRequestNotFound(auth_req_id)
        return row

    async def list_pending_for_user(
        self, session: AsyncSession, user_id: str
    ) -> list[ApprovalRequest]:
        res = await session.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.user_id == user_id,
                ApprovalRequest.status == "pending",
            )
        )
        out: list[ApprovalRequest] = []
        now = datetime.now(UTC)
        for ar in res.scalars().all():
            if _as_utc(ar.expires_at) <= now:
                ar.status = "expired"
                await session.commit()
                continue
            out.append(ar)
        return out

    async def mark_expired_if_needed(
        self, session: AsyncSession, ar: ApprovalRequest
    ) -> ApprovalRequest:
        now = datetime.now(UTC)
        if ar.status == "pending" and _as_utc(ar.expires_at) <= now:
            ar.status = "expired"
            await session.commit()
            await session.refresh(ar)
        return ar

    async def apply_decision(
        self,
        session: AsyncSession,
        ar: ApprovalRequest,
        *,
        decision: str,
        evidence: dict,
    ) -> ApprovalRequest:
        if ar.status != "pending":
            return ar
        now = datetime.now(UTC)
        next_status = "approved" if decision == "approve" else "denied"
        stmt = (
            update(ApprovalRequest)
            .where(
                ApprovalRequest.auth_req_id == ar.auth_req_id,
                ApprovalRequest.status == "pending",
            )
            .values(
                status=next_status,
                decided_at=now,
                approval_evidence=evidence,
            )
        )
        result = await session.execute(stmt)
        if result.rowcount != 1:
            await session.rollback()
            latest = await self.get(session, ar.auth_req_id)
            raise ApprovalDecisionConflict(latest.status)
        await session.commit()
        return await self.get(session, ar.auth_req_id)

    async def attach_consent(
        self, session: AsyncSession, ar: ApprovalRequest, consent_id: str
    ) -> None:
        ar.consent_id = consent_id
        await session.commit()
