from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import current_student
from ..auth.passwords import verify_password
from ..db.models import Student
from ..db.session import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    student_number: str
    password: str


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    student = await session.get(Student, body.student_number)
    if student is None or not verify_password(body.password, student.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_credentials")
    request.session["student_number"] = student.student_number
    return {
        "status": "ok",
        "student_number": student.student_number,
        "first_name": student.first_name,
        "last_name": student.last_name,
    }


@router.post("/logout")
async def logout(request: Request, response: Response):
    request.session.clear()
    response.delete_cookie("kepler_twin_sid")
    return {"status": "ok"}


@router.get("/me")
async def me(student: Student = Depends(current_student)):
    return {
        "student_number": student.student_number,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "email": student.email,
        "department": student.department,
        "faculty": student.faculty,
        "gpa": student.gpa,
        "total_credits": student.total_credits,
        "max_credits": student.max_credits,
    }
