from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import current_student
from ..db.models import Course, Enrollment, RegistrationPeriod, Student
from ..db.session import get_session

router = APIRouter(prefix="/api/enrollments", tags=["enrollments"])


class EnrollmentCreate(BaseModel):
    student_number: str
    crn: str


async def _active_period(session: AsyncSession) -> RegistrationPeriod:
    result = await session.execute(
        select(RegistrationPeriod).where(RegistrationPeriod.is_active.is_(True))
    )
    period = result.scalars().first()
    if period is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_active_registration_period")
    now = datetime.utcnow()
    if not (period.starts_at <= now <= period.ends_at):
        raise HTTPException(status.HTTP_409_CONFLICT, "registration_period_closed")
    return period


@router.post("", status_code=201)
async def add_course(
    body: EnrollmentCreate,
    session: AsyncSession = Depends(get_session),
    student: Student = Depends(current_student),
):
    if isinstance(student, Student) and student.student_number != body.student_number:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "resource.cross_user_access")
    period = await _active_period(session)

    student = await session.get(Student, body.student_number)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student_not_found")

    course = await session.get(Course, body.crn)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "course_not_found")

    if course.semester != period.semester:
        raise HTTPException(status.HTTP_409_CONFLICT, "course_not_in_active_semester")

    existing = await session.execute(
        select(Enrollment).where(
            Enrollment.student_number == body.student_number,
            Enrollment.crn == body.crn,
        )
    )
    if existing.scalars().first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_enrolled")

    if course.enrolled_count >= course.capacity:
        raise HTTPException(status.HTTP_409_CONFLICT, "course_full")

    if student.total_credits + course.credits > student.max_credits:
        raise HTTPException(status.HTTP_409_CONFLICT, "credit_limit_exceeded")

    if course.day != "Tanımsız":
        my_courses = await session.execute(
            select(Course)
            .join(Enrollment, Enrollment.crn == Course.crn)
            .where(Enrollment.student_number == body.student_number)
        )
        for other in my_courses.scalars().all():
            if other.day == course.day and _overlap(
                other.time_start, other.time_end, course.time_start, course.time_end
            ):
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"time_conflict_with_{other.crn}",
                )

    session.add(
        Enrollment(
            student_number=body.student_number,
            crn=body.crn,
            semester=period.semester,
        )
    )
    course.enrolled_count += 1
    student.total_credits += course.credits
    await session.commit()

    return {
        "status": "ok",
        "student_number": body.student_number,
        "crn": body.crn,
        "course_code": course.course_code,
        "course_number": course.course_number,
        "title": course.title,
    }


@router.delete("/{student_number}/{crn}")
async def drop_course(
    student_number: str,
    crn: str,
    session: AsyncSession = Depends(get_session),
    student: Student = Depends(current_student),
):
    if isinstance(student, Student) and student.student_number != student_number:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "resource.cross_user_access")
    await _active_period(session)

    result = await session.execute(
        select(Enrollment).where(
            Enrollment.student_number == student_number,
            Enrollment.crn == crn,
        )
    )
    enrollment = result.scalars().first()
    if enrollment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "enrollment_not_found")

    course = await session.get(Course, crn)
    student = await session.get(Student, student_number)

    await session.delete(enrollment)
    if course:
        course.enrolled_count = max(0, course.enrolled_count - 1)
    if student and course:
        student.total_credits = max(0, student.total_credits - course.credits)

    await session.commit()
    return {"status": "ok", "student_number": student_number, "crn": crn}


def _overlap(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    return a_start < b_end and b_start < a_end
