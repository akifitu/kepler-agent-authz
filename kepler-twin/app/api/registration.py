"""Expose registration-period state so the PDP can evaluate whether
high-risk write actions (course.add / course.drop) are allowed *now*.

The Kepler-local ``_active_period`` helper raises 409 when closed; here
we return a non-raising view instead, because the PDP needs to *reason*
about the state, not be blocked by it.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import RegistrationPeriod
from ..db.session import get_session

router = APIRouter(prefix="/api/registration-period", tags=["registration"])


@router.get("")
async def get_registration_period(
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await session.execute(select(RegistrationPeriod))
    periods = result.scalars().all()
    now = datetime.utcnow()

    active = next(
        (p for p in periods if p.is_active and p.starts_at <= now <= p.ends_at),
        None,
    )

    if active is not None:
        return {
            "status": "open",
            "semester": active.semester,
            "starts_at": active.starts_at.isoformat(),
            "ends_at": active.ends_at.isoformat(),
            "server_time": now.isoformat(),
        }

    nearest = next((p for p in periods if p.is_active), None)
    return {
        "status": "closed",
        "semester": nearest.semester if nearest else None,
        "starts_at": nearest.starts_at.isoformat() if nearest else None,
        "ends_at": nearest.ends_at.isoformat() if nearest else None,
        "server_time": now.isoformat(),
    }
