from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import Student
from ..db.session import get_session


async def current_student(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Student:
    student_number = request.session.get("student_number")
    if not student_number:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not_authenticated")
    student = await session.get(Student, student_number)
    if student is None:
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "student_not_found")
    return student
