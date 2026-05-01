from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from ..config import settings


class Base(DeclarativeBase):
    pass


_engine = create_async_engine(f"sqlite+aiosqlite:///{settings.db_path}", future=True)
_SessionLocal = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)


async def _column_names(conn, table: str) -> set[str]:
    rows = await conn.exec_driver_sql(f"PRAGMA table_info({table})")
    return {row[1] for row in rows}


async def _apply_additive_migrations(conn) -> None:
    users = await _column_names(conn, "users")
    if "display_name" not in users:
        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN display_name VARCHAR")
    if "mobile_password_hash" not in users:
        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN mobile_password_hash VARCHAR")

    devices = await _column_names(conn, "devices")
    if "platform" not in devices:
        await conn.exec_driver_sql("ALTER TABLE devices ADD COLUMN platform VARCHAR")
    if "model" not in devices:
        await conn.exec_driver_sql("ALTER TABLE devices ADD COLUMN model VARCHAR")
    if "app_client_id" not in devices:
        await conn.exec_driver_sql("ALTER TABLE devices ADD COLUMN app_client_id VARCHAR")
    if "registered_via" not in devices:
        await conn.exec_driver_sql(
            "ALTER TABLE devices ADD COLUMN registered_via VARCHAR DEFAULT 'admin_pairing'"
        )
    await conn.execute(
        text(
            "UPDATE devices SET registered_via = 'admin_pairing' "
            "WHERE registered_via IS NULL OR registered_via = ''"
        )
    )


async def init_db() -> None:
    from ..domain import models  # noqa: F401
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _apply_additive_migrations(conn)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with _SessionLocal() as session:
        yield session


def session_factory() -> async_sessionmaker[AsyncSession]:
    return _SessionLocal
