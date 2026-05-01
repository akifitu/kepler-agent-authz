from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException

from shared.kepler_common.correlation import RequestIdMiddleware, propagate_headers
from shared.kepler_common.logging_setup import configure_logging, get_logger

from .api import decide, webhook
from .api import inbox as inbox_api
from .config import settings
from .runtime import device

configure_logging("mobile-simulator", level=settings.log_level)
log = get_logger("mobile-simulator")


async def _register_device() -> None:
    """Ensure user + device are registered with the Auth Server.

    For the PoC we only auto-register when the default user is already
    seeded. Failures are logged but non-fatal so the simulator still boots.
    The admin endpoints on the Auth Server require ``X-Admin-Token``; the
    simulator obtains it from its own config (see ``config.py``).
    """
    admin_headers = {**propagate_headers(), "X-Admin-Token": settings.admin_token}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            user_resp = await client.get(
                f"{settings.auth_server_url}/v1/users/{settings.default_user_id}",
                headers=admin_headers,
            )
            if user_resp.status_code != 200:
                log.warning("mobile.user_not_found", user=settings.default_user_id)
                return

            devices = await client.get(
                f"{settings.auth_server_url}/v1/users/{settings.default_user_id}/devices",
                headers=admin_headers,
            )
            existing = {d["device_id"] for d in devices.json().get("items", [])}
            if settings.device_id in existing:
                return

            pair = await client.post(
                f"{settings.auth_server_url}/v1/users/{settings.default_user_id}/devices",
                json={
                    "user_id": settings.default_user_id,
                    "device_id": settings.device_id,
                    "public_key_pem": device.public_pem(),
                },
                headers=admin_headers,
            )
            if pair.status_code >= 400:
                log.warning("mobile.pair_failed", status=pair.status_code, body=pair.text)
            else:
                log.info("mobile.device_paired", device_id=settings.device_id)
    except Exception as err:
        log.warning("mobile.register_failed", error=str(err))


@asynccontextmanager
async def lifespan(_: FastAPI):
    await _register_device()
    yield


app = FastAPI(title="Kepler Mobile Simulator", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestIdMiddleware)

app.include_router(webhook.router)
app.include_router(inbox_api.router)
app.include_router(decide.router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, object]:
    try:
        if not Path(settings.device_key_path).exists():
            raise RuntimeError("device_key_missing")
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.auth_server_url.rstrip('/')}/healthz")
            resp.raise_for_status()
    except Exception as err:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "error": err.__class__.__name__},
        ) from err
    return {"status": "ready", "checks": {"auth_server": "ok", "device_key": "ok"}}
