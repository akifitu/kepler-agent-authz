from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from shared.kepler_common.correlation import RequestIdMiddleware
from shared.kepler_common.logging_setup import configure_logging, get_logger

from .api import admin, authz, consents, internal, introspect, mobile, well_known
from .config import settings
from .db.seed import seed_if_empty
from .db.session import init_db, session_factory

configure_logging("auth-server", level=settings.log_level)
log = get_logger("auth-server")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    async with session_factory()() as session:
        await seed_if_empty(session, "./services/auth_server/data/seed-data.yaml")
    log.info("auth-server.ready", issuer=settings.jwt_issuer, kid="***")
    yield


app = FastAPI(title="Kepler Auth Server", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestIdMiddleware)

app.include_router(well_known.router)
app.include_router(authz.router)
app.include_router(introspect.router)
app.include_router(mobile.router)
app.include_router(admin.router)
app.include_router(consents.router)
app.include_router(internal.router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, object]:
    try:
        async with session_factory()() as session:
            await session.execute(text("SELECT 1"))
        if not Path(settings.jwt_signing_key_path).exists():
            raise RuntimeError("jwt_signing_key_missing")
    except Exception as err:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "error": err.__class__.__name__},
        ) from err
    return {"status": "ready", "checks": {"db": "ok", "jwt_signing_key": "ok"}}
