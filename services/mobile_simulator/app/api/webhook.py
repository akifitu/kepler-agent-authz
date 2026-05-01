from __future__ import annotations

from fastapi import APIRouter, Request

from ..inbox import inbox

router = APIRouter(tags=["webhook"])


@router.post("/_webhook/push")
async def push(req: Request):
    payload = await req.json()
    inbox.put(payload)
    return {"received": True, "auth_req_id": payload.get("auth_req_id")}
