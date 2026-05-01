from __future__ import annotations

from datetime import datetime
from pathlib import Path

import bcrypt
import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Course, Enrollment, RegistrationPeriod, Student


def _load_shared_users() -> dict[str, dict]:
    shared_path = Path(__file__).resolve().parents[3] / "data" / "shared-demo-users.yaml"
    if not shared_path.exists():
        return {}
    data = yaml.safe_load(shared_path.read_text(encoding="utf-8")) or {}
    return {item["student_number"]: item for item in data.get("users", [])}


async def seed_if_empty(session: AsyncSession, seed_path: str) -> None:
    existing = await session.execute(select(Student).limit(1))
    if existing.scalar_one_or_none() is not None:
        return

    data = yaml.safe_load(Path(seed_path).read_text(encoding="utf-8"))
    shared_users = _load_shared_users()

    rp = data["registration_period"]
    session.add(
        RegistrationPeriod(
            semester=rp["semester"],
            starts_at=datetime.fromisoformat(rp["starts_at"]),
            ends_at=datetime.fromisoformat(rp["ends_at"]),
            is_active=rp.get("is_active", True),
        )
    )

    for s in data["students"]:
        demo = shared_users.get(s["student_number"])
        password = demo["password"] if demo is not None else s["password"]
        session.add(
            Student(
                student_number=s["student_number"],
                first_name=demo["first_name"] if demo is not None else s["first_name"],
                last_name=demo["last_name"] if demo is not None else s["last_name"],
                email=demo["email"] if demo is not None else s["email"],
                department=demo.get("department") if demo and demo.get("department") else s["department"],
                faculty=demo.get("faculty") if demo and demo.get("faculty") else s["faculty"],
                gpa=s.get("gpa", 0.0),
                total_credits=s.get("total_credits", 0),
                max_credits=s.get("max_credits", 30),
                password_hash=bcrypt.hashpw(
                    password.encode(), bcrypt.gensalt()
                ).decode(),
            )
        )

    for c in data["courses"]:
        session.add(
            Course(
                crn=c["crn"],
                course_code=c["course_code"],
                course_number=c["course_number"],
                title=c["title"],
                instructor=c["instructor"],
                credits=c.get("credits", 3),
                capacity=c.get("capacity", 30),
                enrolled_count=0,
                department=c["department"],
                semester=c["semester"],
                day=c["day"],
                time_start=c["time_start"],
                time_end=c["time_end"],
                building=c["building"],
                room=c["room"],
            )
        )

    for e in data.get("enrollments", []):
        session.add(
            Enrollment(
                student_number=e["student_number"],
                crn=e["crn"],
                semester=data["registration_period"]["semester"],
            )
        )

    await session.commit()
