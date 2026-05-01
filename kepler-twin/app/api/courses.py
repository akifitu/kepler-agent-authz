from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import current_student
from ..db.models import Student
from ..db.models import Course
from ..db.session import get_session

router = APIRouter(prefix="/api/courses", tags=["courses"])


def _serialize(c: Course) -> dict:
    return {
        "crn": c.crn,
        "course_code": c.course_code,
        "course_number": c.course_number,
        "title": c.title,
        "instructor": c.instructor,
        "credits": c.credits,
        "capacity": c.capacity,
        "enrolled_count": c.enrolled_count,
        "department": c.department,
        "semester": c.semester,
        "day": c.day,
        "time_start": c.time_start,
        "time_end": c.time_end,
        "building": c.building,
        "room": c.room,
    }


@router.get("")
async def list_courses(
    q: str | None = Query(default=None, description="keyword search"),
    department: str | None = None,
    semester: str | None = None,
    session: AsyncSession = Depends(get_session),
    _student: Student = Depends(current_student),
):
    stmt = select(Course)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Course.title.ilike(like),
                Course.course_code.ilike(like),
                Course.course_number.ilike(like),
                Course.crn.ilike(like),
                Course.instructor.ilike(like),
            )
        )
    if department:
        stmt = stmt.where(Course.department == department)
    if semester:
        stmt = stmt.where(Course.semester == semester)
    stmt = stmt.order_by(Course.course_code, Course.course_number)
    result = await session.execute(stmt)
    return {"items": [_serialize(c) for c in result.scalars().all()]}


@router.get("/{crn}")
async def get_course(
    crn: str,
    session: AsyncSession = Depends(get_session),
    _student: Student = Depends(current_student),
):
    course = await session.get(Course, crn)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "course_not_found")
    return _serialize(course)
