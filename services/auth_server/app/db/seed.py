from __future__ import annotations

from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.kepler_common.demo_users import load_demo_users

from ..domain.models import Agent, User
from ..security import hash_client_secret, hash_user_password


async def seed_if_empty(session: AsyncSession, seed_file: str | Path) -> None:
    path = Path(seed_file)
    if not path.exists():
        return

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    seeded_user_ids: set[str] = set()
    for demo in load_demo_users().users:
        existing = await session.get(User, demo.user_id)
        if existing is None:
            session.add(
                User(
                    user_id=demo.user_id,
                    email=demo.email,
                    kepler_student_id=demo.student_number,
                    display_name=demo.display_name,
                    mobile_password_hash=hash_user_password(demo.password),
                    status="active",
                )
            )
        else:
            if existing.kepler_student_id != demo.student_number:
                existing.kepler_student_id = demo.student_number
            if not existing.display_name:
                existing.display_name = demo.display_name
            if not existing.mobile_password_hash:
                existing.mobile_password_hash = hash_user_password(demo.password)
            if not existing.email:
                existing.email = demo.email
        seeded_user_ids.add(demo.user_id)

    for u in data.get("users", []):
        user_id = u.get("user_id")
        if user_id in seeded_user_ids:
            continue
        existing = await session.get(User, user_id)
        if existing is not None:
            continue
        payload = dict(u)
        password = payload.pop("mobile_password", None)
        if password is not None:
            payload["mobile_password_hash"] = hash_user_password(password)
        session.add(User(**payload))

    for a in data.get("agents", []):
        client_id = a.get("client_id")
        if client_id and await session.get(Agent, client_id) is not None:
            continue
        plaintext_secret = a.pop("client_secret", None)
        if plaintext_secret is None:
            continue
        session.add(Agent(client_secret_hash=hash_client_secret(plaintext_secret), **a))

    await session.commit()
