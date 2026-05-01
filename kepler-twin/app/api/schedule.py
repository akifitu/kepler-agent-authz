from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import current_student
from ..db.models import Course, Enrollment, Student
from ..db.session import get_session

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


@router.get("/{student_number}")
async def get_schedule(
    student_number: str,
    session: AsyncSession = Depends(get_session),
    student: Student = Depends(current_student),
):
    if isinstance(student, Student) and student.student_number != student_number:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "resource.cross_user_access")
    student = await session.get(Student, student_number)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student_not_found")

    result = await session.execute(
        select(Enrollment, Course)
        .join(Course, Course.crn == Enrollment.crn)
        .where(Enrollment.student_number == student_number)
        .order_by(Course.day, Course.time_start)
    )
    rows = result.all()

    items = [
        {
            "crn": course.crn,
            "course_code": course.course_code,
            "course_number": course.course_number,
            "title": course.title,
            "instructor": course.instructor,
            "credits": course.credits,
            "day": course.day,
            "time_start": course.time_start,
            "time_end": course.time_end,
            "building": course.building,
            "room": course.room,
            "semester": enrollment.semester,
        }
        for enrollment, course in rows
    ]

    return {
        "student_number": student.student_number,
        "full_name": f"{student.first_name} {student.last_name}",
        "semester": items[0]["semester"] if items else None,
        "items": items,
    }
