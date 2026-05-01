from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException

from shared.kepler_common.correlation import RequestIdMiddleware
from shared.kepler_common.logging_setup import configure_logging, get_logger

from .api import decision
from .config import settings

configure_logging("pdp", level=settings.log_level)
log = get_logger("pdp")

app = FastAPI(title="Kepler PDP", version="0.1.0")
app.add_middleware(RequestIdMiddleware)

app.include_router(decision.router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, object]:
    checks = {
        "policy_file": Path(settings.policy_file_path).exists(),
        "risk_config": Path(settings.risk_config_path).exists(),
    }
    if not all(checks.values()):
        raise HTTPException(status_code=503, detail={"status": "not_ready", "checks": checks})
    return {"status": "ready", "checks": {name: "ok" for name in checks}}
