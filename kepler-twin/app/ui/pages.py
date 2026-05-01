from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import func

from ..api.enrollments import drop_course as api_drop
from ..auth.dependencies import current_student
from ..auth.passwords import verify_password
from ..db.models import Course, Enrollment, Student
from ..db.session import get_session

templates = Jinja2Templates(directory="app/templates")
router = APIRouter(prefix="/ui", tags=["ui"])


def _render(request: Request, template: str, **ctx):
    return templates.TemplateResponse(request, template, ctx)


# ── Login ──────────────────────────────────────────────────────────────────────

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if request.session.get("student_number"):
        return RedirectResponse("/ui/schedule", status_code=302)
    return _render(request, "login.html")


@router.post("/login", response_class=HTMLResponse)
async def login_submit(
    request: Request,
    student_number: str = Form(...),
    password: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    student = await session.get(Student, student_number)
    if student is None or not verify_password(password, student.password_hash):
        return _render(
            request, "login.html",
            error="Öğrenci numarası veya parola hatalı.",
            student_number=student_number,
        )
    request.session["student_number"] = student.student_number
    return RedirectResponse("/ui/schedule", status_code=302)


@router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/ui/login", status_code=302)


# ── Schedule ───────────────────────────────────────────────────────────────────

@router.get("/schedule", response_class=HTMLResponse)
async def schedule_page(
    request: Request,
    student: Student = Depends(current_student),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Enrollment, Course)
        .join(Course, Course.crn == Enrollment.crn)
        .where(Enrollment.student_number == student.student_number)
        .order_by(Course.day, Course.time_start)
    )
    rows = result.all()

    items = [
        {
            "crn": c.crn,
            "course_code": c.course_code,
            "course_number": c.course_number,
            "title": c.title,
            "day": c.day,
            "time_start": c.time_start,
            "time_end": c.time_end,
            "building": c.building,
            "room": c.room,
            "semester": e.semester,
        }
        for e, c in rows
    ]

    semester = items[0]["semester"] if items else "—"

    flash = None
    kind = request.query_params.get("kind")
    msg = request.query_params.get("msg")
    if kind and msg:
        flash = {"kind": kind, "msg": msg}

    return _render(
        request, "schedule.html",
        student=student,
        active_page="schedule",
        items=items,
        semester=semester,
        flash=flash,
    )


# ── Add course (CRN control page) ──────────────────────────────────────────────

@router.get("/add-course", response_class=HTMLResponse)
async def add_course_page(
    request: Request,
    student: Student = Depends(current_student),
):
    return _render(request, "add_course.html", student=student, active_page="add-course")


# ── Drop (from schedule page) ──────────────────────────────────────────────────

@router.post("/drop")
async def drop_via_form(
    request: Request,
    crn: str = Form(...),
    student: Student = Depends(current_student),
    session: AsyncSession = Depends(get_session),
):
    try:
        await api_drop(student.student_number, crn, session)
        return RedirectResponse(
            f"/ui/schedule?kind=success&msg={crn}+dersi+bırakıldı.",
            status_code=302,
        )
    except HTTPException as e:
        return RedirectResponse(
            f"/ui/schedule?kind=error&msg=Bırakılamadı:+{e.detail}",
            status_code=302,
        )


# ── Profile ────────────────────────────────────────────────────────────────────

@router.get("/profile", response_class=HTMLResponse)
async def profile_page(
    request: Request,
    student: Student = Depends(current_student),
    session: AsyncSession = Depends(get_session),
):
    count_result = await session.execute(
        select(func.count(Enrollment.id)).where(
            Enrollment.student_number == student.student_number
        )
    )
    enrolled_count = count_result.scalar_one() or 0
    remaining = max(0, student.max_credits - student.total_credits)
    return _render(
        request,
        "profile.html",
        student=student,
        active_page="profile",
        enrolled_count=enrolled_count,
        remaining_credits=remaining,
    )


# ── Root redirect ──────────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return RedirectResponse("/ui/schedule", status_code=302)
