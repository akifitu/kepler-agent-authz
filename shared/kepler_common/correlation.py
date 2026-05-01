"""Request-id correlation: generation, FastAPI middleware, httpx propagation.

Every inbound request is stamped with an X-Request-Id (UUIDv4) if missing and
bound to a contextvar so that structured-log calls anywhere in the request
lifecycle emit the same correlation id.
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

REQUEST_ID_HEADER = "X-Request-Id"

_current_request_id: ContextVar[str | None] = ContextVar("current_request_id", default=None)


def new_request_id() -> str:
    return str(uuid.uuid4())


def get_request_id() -> str:
    rid = _current_request_id.get()
    if rid is None:
        rid = new_request_id()
        _current_request_id.set(rid)
    return rid


def set_request_id(rid: str) -> None:
    _current_request_id.set(rid)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get(REQUEST_ID_HEADER) or new_request_id()
        token = _current_request_id.set(rid)
        try:
            response = await call_next(request)
        finally:
            _current_request_id.reset(token)
        response.headers[REQUEST_ID_HEADER] = rid
        return response


def propagate_headers() -> dict[str, str]:
    """Headers to forward to downstream services so correlation is preserved."""
    return {REQUEST_ID_HEADER: get_request_id()}
