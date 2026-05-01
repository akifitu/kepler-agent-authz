from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from .api import auth as auth_api
from .api import courses as courses_api
from .api import enrollments as enrollments_api
from .api import internal as internal_api
from .api import registration as registration_api
from .api import schedule as schedule_api
from .ui import pages as ui_pages
from .config import settings
from .db.seed import seed_if_empty
from .db.session import _SessionLocal, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with _SessionLocal() as session:
        await seed_if_empty(session, settings.seed_path)
    yield


app = FastAPI(title="Kepler Twin", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    session_cookie=settings.session_cookie_name,
    same_site="lax",
    https_only=settings.session_cookie_secure,
)

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

app.include_router(auth_api.router)
app.include_router(courses_api.router)
app.include_router(enrollments_api.router)
app.include_router(schedule_api.router)
app.include_router(registration_api.router)
app.include_router(internal_api.router)
app.include_router(ui_pages.router)


@app.exception_handler(HTTPException)
async def kepler_http_exception_handler(request: Request, exc: HTTPException):
    if request.url.path.startswith("/ui/") and exc.status_code == 401:
        return RedirectResponse("/ui/login", status_code=302)
    return await http_exception_handler(request, exc)


@app.get("/")
async def root():
    return RedirectResponse("/ui/login", status_code=302)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict:
    try:
        async with _SessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception as err:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "error": err.__class__.__name__},
        ) from err
    return {"status": "ready", "checks": {"db": "ok"}}
