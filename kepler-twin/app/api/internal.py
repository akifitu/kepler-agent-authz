"""Service-to-service endpoints for the Gateway (PEP).

The Gateway receives agent-originated requests, validates delegated tokens
with the Auth Server, consults the PDP, and — on allow — forwards the
concrete action here using an ``X-Service-Token`` header. These endpoints
do NOT use the browser session cookie; agents have no user session.

The mapping between agent actions and endpoints is:

    show.program      → GET    /internal/schedule/{student_number}
    course.search     → GET    /internal/courses
                         GET    /internal/courses/{crn}
    course.add        → POST   /internal/enrollments         (high-risk)
    course.drop       → DELETE /internal/enrollments/{sn}/{crn}  (high-risk)

Also exposes ``GET /internal/registration-period`` so the PDP can reason
about whether the current semester is actively accepting add/drop.
"""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db.session import get_session
from .courses import get_course as api_get_course
from .courses import list_courses as api_list_courses
from .enrollments import EnrollmentCreate
from .enrollments import add_course as api_add_course
from .enrollments import drop_course as api_drop_course
from .registration import get_registration_period as api_reg_period
from .schedule import get_schedule as api_get_schedule


def require_service_token(
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
) -> None:
    """Validate the shared secret used by the Gateway.

    Uses ``hmac.compare_digest`` to avoid timing-oracle leaks.
    """
    expected = settings.service_token
    if not expected:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "service_token_not_configured",
        )
    if not x_service_token or not hmac.compare_digest(x_service_token, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_service_token")


router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(require_service_token)],
)


# ── show.program ───────────────────────────────────────────────────────────────

@router.get("/schedule/{student_number}")
async def internal_schedule(
    student_number: str,
    session: AsyncSession = Depends(get_session),
):
    return await api_get_schedule(student_number, session)


# ── course.search ──────────────────────────────────────────────────────────────

@router.get("/courses")
async def internal_list_courses(
    q: str | None = Query(default=None),
    department: str | None = Query(default=None),
    semester: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
):
    return await api_list_courses(q=q, department=department, semester=semester, session=session)


@router.get("/courses/{crn}")
async def internal_get_course(
    crn: str,
    session: AsyncSession = Depends(get_session),
):
    return await api_get_course(crn, session)


# ── course.add (high-risk) ─────────────────────────────────────────────────────

@router.post("/enrollments", status_code=201)
async def internal_add_enrollment(
    body: EnrollmentCreate,
    session: AsyncSession = Depends(get_session),
):
    return await api_add_course(body, session)


# ── course.drop (high-risk) ────────────────────────────────────────────────────

@router.delete("/enrollments/{student_number}/{crn}")
async def internal_drop_enrollment(
    student_number: str,
    crn: str,
    session: AsyncSession = Depends(get_session),
):
    return await api_drop_course(student_number, crn, session)


# ── Registration period (for PDP) ──────────────────────────────────────────────

@router.get("/registration-period")
async def internal_registration_period(
    session: AsyncSession = Depends(get_session),
):
    return await api_reg_period(session)
