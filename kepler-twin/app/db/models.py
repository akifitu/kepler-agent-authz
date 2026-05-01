from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


class Student(Base):
    __tablename__ = "students"

    student_number: Mapped[str] = mapped_column(String, primary_key=True)
    first_name: Mapped[str] = mapped_column(String)
    last_name: Mapped[str] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, unique=True)
    department: Mapped[str] = mapped_column(String)
    faculty: Mapped[str] = mapped_column(String)
    gpa: Mapped[float] = mapped_column(default=0.0)
    total_credits: Mapped[int] = mapped_column(default=0)
    max_credits: Mapped[int] = mapped_column(default=30)
    password_hash: Mapped[str] = mapped_column(String)

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Course(Base):
    __tablename__ = "courses"

    crn: Mapped[str] = mapped_column(String, primary_key=True)
    course_code: Mapped[str] = mapped_column(String, index=True)
    course_number: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    instructor: Mapped[str] = mapped_column(String)
    credits: Mapped[int] = mapped_column(default=3)
    capacity: Mapped[int] = mapped_column(default=30)
    enrolled_count: Mapped[int] = mapped_column(default=0)
    department: Mapped[str] = mapped_column(String, index=True)
    semester: Mapped[str] = mapped_column(String, index=True)
    day: Mapped[str] = mapped_column(String)
    time_start: Mapped[str] = mapped_column(String)
    time_end: Mapped[str] = mapped_column(String)
    building: Mapped[str] = mapped_column(String)
    room: Mapped[str] = mapped_column(String)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_number", "crn", name="uq_enrollment"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_number: Mapped[str] = mapped_column(ForeignKey("students.student_number"))
    crn: Mapped[str] = mapped_column(ForeignKey("courses.crn"))
    semester: Mapped[str] = mapped_column(String)
    enrolled_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    student: Mapped["Student"] = relationship(back_populates="enrollments")
    course: Mapped["Course"] = relationship()


class RegistrationPeriod(Base):
    __tablename__ = "registration_periods"

    semester: Mapped[str] = mapped_column(String, primary_key=True)
    starts_at: Mapped[datetime] = mapped_column()
    ends_at: Mapped[datetime] = mapped_column()
    is_active: Mapped[bool] = mapped_column(default=True)
