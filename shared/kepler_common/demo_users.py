from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class DemoUser(BaseModel):
    user_id: str
    student_number: str
    email: str
    display_name: str
    first_name: str
    last_name: str
    department: str | None = None
    faculty: str | None = None
    password: str


class DemoUsers(BaseModel):
    users: list[DemoUser] = Field(default_factory=list)

    def by_student_number(self) -> dict[str, DemoUser]:
        return {user.student_number: user for user in self.users}

    def by_user_id(self) -> dict[str, DemoUser]:
        return {user.user_id: user for user in self.users}


def default_demo_users_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "shared-demo-users.yaml"


def load_demo_users(path: str | Path | None = None) -> DemoUsers:
    resolved = Path(path) if path is not None else default_demo_users_path()
    if not resolved.exists():
        return DemoUsers()
    with open(resolved, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return DemoUsers.model_validate(raw)
