from __future__ import annotations

import httpx
from fastapi import FastAPI, HTTPException

from shared.kepler_common.correlation import RequestIdMiddleware
from shared.kepler_common.logging_setup import configure_logging, get_logger

from .api import actions, catalog
from .config import settings

configure_logging("gateway", level=settings.log_level)
log = get_logger("gateway")

app = FastAPI(title="Kepler Gateway (PEP)", version="0.1.0")
app.add_middleware(RequestIdMiddleware)

app.include_router(catalog.router)
app.include_router(actions.router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, object]:
    checks = {
        "auth_jwks": f"{settings.auth_server_url.rstrip('/')}/.well-known/jwks.json",
        "pdp": f"{settings.pdp_url.rstrip('/')}/healthz",
        "kepler": f"{settings.kepler_url.rstrip('/')}/healthz",
    }
    results: dict[str, str] = {}
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            for name, url in checks.items():
                resp = await client.get(url)
                resp.raise_for_status()
                results[name] = "ok"
    except Exception as err:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "error": err.__class__.__name__, "checks": results},
        ) from err
    return {"status": "ready", "checks": results}
