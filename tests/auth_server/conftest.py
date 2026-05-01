"""Lightweight fixtures for auth_server unit tests.

The root ``tests/conftest.py`` ``harness`` fixture spins up four FastAPI
apps at once, which is overkill for pure-Python tests of the ciba /
consent / token-minter services. Here we expose a single-purpose fixture
that only creates an async SQLite database with the auth-server models
applied, plus a TokenMinter bound to a throwaway Ed25519 key.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest_asyncio.fixture
async def auth_session(tmp_path: Path) -> AsyncIterator[AsyncSession]:
    db_path = tmp_path / "auth-unit.sqlite3"
    url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_async_engine(url)

    # Re-import models through the db.session module so the declarative Base
    # sees all tables.
    from services.auth_server.app.db.session import Base
    from services.auth_server.app.domain import models  # noqa: F401 — registers mappers

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def token_minter(tmp_path: Path):
    key_path = tmp_path / "ed25519.pem"
    os.environ.setdefault("AUTH_JWT_SIGNING_KEY_PATH", str(key_path))
    from services.auth_server.app.crypto.keys import KeyManager
    from services.auth_server.app.services.token_minter import TokenMinter

    keys = KeyManager(str(key_path), kid="test-kid")
    minter = TokenMinter(keys, issuer="http://auth-unit-test")
    return minter
