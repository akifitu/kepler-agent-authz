"""Pytest harness: in-process wiring of all five services.

Approach:
- Each service is a FastAPI `app` we talk to via `httpx.AsyncClient(transport=ASGITransport)`.
- The services still expect to reach *each other* by URL; we work around this by
  monkey-patching the HTTP-client factories in `auth_server.services.mobile_push`,
  `gateway.app.pep.*`, and `mobile_simulator.app.api.decide` to route traffic through
  the same ASGI transports.
- Every test uses a fresh temp dir for DBs, keys, and audit logs.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio


def _set_env_for_tests(tmp: Path) -> None:
    # Kepler Twin (http://127.0.0.1:9000) is a standalone FastAPI app with its
    # own venv. It is NOT imported into this in-process test harness. Tests
    # that need the full Gateway→Kepler path should run against the live
    # services (see scripts/run-all-dev.sh + scripts/demo-*.sh). In-process
    # tests here cover auth-server / PDP / gateway behaviour up to the Kepler
    # call boundary; the ``kepler-test`` host is intentionally absent so any
    # accidental attempt to reach it fails cleanly with 502.
    os.environ["AUTH_DB_PATH"] = str(tmp / "auth.sqlite3")
    os.environ["AUTH_JWT_SIGNING_KEY_PATH"] = str(tmp / "keys" / "auth_ed25519.pem")
    os.environ["AUTH_JWT_KEY_ID"] = "test-key"
    os.environ["AUTH_JWT_ISSUER"] = "http://auth-test"
    os.environ["AUTH_APPROVAL_REQUEST_TTL"] = "60"
    os.environ["AUTH_AUTO_APPROVE"] = "false"
    os.environ["AUTH_MOBILE_PUSH_WEBHOOK_URL"] = "http://mobile-test/_webhook/push"

    os.environ["GATEWAY_AUTH_SERVER_URL"] = "http://auth-test"
    os.environ["GATEWAY_PDP_URL"] = "http://pdp-test"
    # Token validator in the gateway compares iss/aud against its own expected
    # values — the in-process harness overrides AUTH_JWT_ISSUER above, so we
    # must mirror it here or every minted token would be rejected with
    # token.bad_iss before the test even reaches the business logic.
    os.environ["GATEWAY_EXPECTED_ISSUER"] = "http://auth-test"
    os.environ["GATEWAY_EXPECTED_AUDIENCE"] = "kepler-gateway"
    # Kepler Twin is not part of the in-process harness; point at a sentinel
    # host so any accidental call surfaces as a 502 we can assert on.
    os.environ["GATEWAY_KEPLER_URL"] = "http://kepler-test"
    os.environ["GATEWAY_INTROSPECTION_CACHE_TTL"] = "0"
    os.environ["GATEWAY_AUTH_SERVER_SERVICE_TOKEN"] = "test-gw-svc-token"
    os.environ["AUTH_GATEWAY_SERVICE_TOKEN"] = "test-gw-svc-token"
    os.environ["AUTH_ADMIN_TOKEN"] = "test-admin-token"

    os.environ["PDP_POLICY_FILE_PATH"] = "./config/policies/default.yaml"
    os.environ["PDP_RISK_CONFIG_PATH"] = "./config/risk-signals.yaml"

    os.environ["MOBILE_AUTH_SERVER_URL"] = "http://auth-test"
    os.environ["MOBILE_DEVICE_KEY_PATH"] = str(tmp / "keys" / "mobile_ed25519.pem")
    os.environ["MOBILE_DEFAULT_USER_ID"] = "user-alice"
    os.environ["MOBILE_DEVICE_ID"] = "device-test-001"
    os.environ["MOBILE_AUTH_ADMIN_TOKEN"] = "test-admin-token"

    audit = tmp / "audit"
    audit.mkdir(parents=True, exist_ok=True)
    os.environ["AUDIT_LOG_PATH"] = str(audit)
    os.environ["LOG_LEVEL"] = "WARNING"
    (tmp / "keys").mkdir(parents=True, exist_ok=True)


class _Harness:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.audit_dir = tmp / "audit"
        self._kepler_courses = {
            "23604": {
                "crn": "23604",
                "course_code": "EHB",
                "course_number": "465E",
                "title": "Fiberoptic Com. Systems",
                "instructor": "Onur Kurt",
                "credits": 3,
                "day": "Cuma",
                "time_start": "08:30",
                "time_end": "11:29",
                "building": "EEB",
                "room": "5102",
                "semester": "2025-2026 Bahar",
            },
            "23603": {
                "crn": "23603",
                "course_code": "EHB",
                "course_number": "354E",
                "title": "Object Oriented Programming",
                "instructor": "Mehmet Çayören",
                "credits": 3,
                "day": "Salı",
                "time_start": "08:30",
                "time_end": "11:29",
                "building": "EEB",
                "room": "2106",
                "semester": "2025-2026 Bahar",
            },
            "CS401": {
                "crn": "CS401",
                "course_code": "CS",
                "course_number": "401",
                "title": "Advanced Topics",
                "instructor": "Test Instructor",
                "credits": 3,
                "day": "Pazartesi",
                "time_start": "08:30",
                "time_end": "11:29",
                "building": "EEB",
                "room": "5301",
                "semester": "2025-2026 Bahar",
            },
        }
        self._kepler_schedules = {
            "090220101": [self._kepler_courses["23603"]],
            "090220102": [],
        }

        # Import apps AFTER env is set and reload runtime modules if needed.
        from services.auth_server.app.main import app as auth_app
        from services.gateway.app.main import app as gateway_app
        from services.mobile_simulator.app.main import app as mobile_app
        from services.pdp.app.main import app as pdp_app

        self.apps = {
            "auth-test": auth_app,
            "gateway-test": gateway_app,
            "pdp-test": pdp_app,
            "mobile-test": mobile_app,
        }

        self._transports = {
            host: httpx.ASGITransport(app=app) for host, app in self.apps.items()
        }

    def _mount(self) -> httpx.MockTransport:
        """Route cross-service HTTP calls to the right ASGI app by host."""
        async def handler(request: httpx.Request) -> httpx.Response:
            host = request.url.host
            if host == "kepler-test":
                return self._handle_fake_kepler(request)
            transport = self._transports.get(host)
            if transport is None:
                return httpx.Response(502, json={"error": f"unknown_host:{host}"})
            # Keep the original method/path/body but hand off to the ASGI transport.
            return await transport.handle_async_request(request)
        return httpx.MockTransport(handler)

    def _handle_fake_kepler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        method = request.method.upper()

        if path == "/internal/registration-period":
            return httpx.Response(200, json={"status": "open", "semester": "2025-2026 Bahar"})

        if path.startswith("/internal/schedule/") and method == "GET":
            student_number = path.rsplit("/", 1)[-1]
            items = self._kepler_schedules.get(student_number, [])
            return httpx.Response(
                200,
                json={
                    "student_number": student_number,
                    "full_name": "Test Student",
                    "semester": "2025-2026 Bahar",
                    "items": items,
                },
            )

        if path == "/internal/enrollments" and method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            student_number = body["student_number"]
            crn = body["crn"]
            course = self._kepler_courses.get(crn)
            if course is None:
                return httpx.Response(404, json={"detail": "course_not_found"})
            schedule = self._kepler_schedules.setdefault(student_number, [])
            if any(item["crn"] == crn for item in schedule):
                return httpx.Response(409, json={"detail": "already_enrolled"})
            schedule.append(course)
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "student_number": student_number,
                    "crn": crn,
                    "course_code": course["course_code"],
                    "course_number": course["course_number"],
                    "title": course["title"],
                },
            )

        if path.startswith("/internal/enrollments/") and method == "DELETE":
            _, _, student_number, crn = path.strip("/").split("/", 3)
            schedule = self._kepler_schedules.setdefault(student_number, [])
            kept = [item for item in schedule if item["crn"] != crn]
            if len(kept) == len(schedule):
                return httpx.Response(404, json={"detail": "enrollment_not_found"})
            self._kepler_schedules[student_number] = kept
            return httpx.Response(200, json={"status": "ok", "student_number": student_number, "crn": crn})

        if path == "/internal/courses" and method == "GET":
            q = (request.url.params.get("q") or "").lower()
            department = request.url.params.get("department")
            items = []
            for course in self._kepler_courses.values():
                if department and course["course_code"] != department:
                    continue
                if q and q not in course["title"].lower() and q not in course["course_code"].lower():
                    continue
                items.append(course)
            return httpx.Response(200, json={"items": items})

        return httpx.Response(502, json={"error": f"unknown_kepler_path:{path}"})

    def patch_http(self, monkeypatch):
        mock = self._mount()

        real_async_client = httpx.AsyncClient

        def factory(*args, **kwargs):
            kwargs.setdefault("transport", mock)
            return real_async_client(*args, **kwargs)

        monkeypatch.setattr(httpx, "AsyncClient", factory)

    def client(self, host: str) -> httpx.AsyncClient:
        transport = self._transports[host]
        return httpx.AsyncClient(transport=transport, base_url=f"http://{host}")


@pytest_asyncio.fixture
async def harness(monkeypatch) -> AsyncIterator[_Harness]:
    tmp = Path(tempfile.mkdtemp(prefix="kepler-test-"))
    _set_env_for_tests(tmp)

    # Invalidate cached settings/runtime modules from any previous test session.
    import importlib
    import sys

    prefixes = (
        "services.auth_server",
        "services.gateway",
        "services.pdp",
        "services.mobile_simulator",
        "shared.kepler_common",
    )
    for mod_name in list(sys.modules):
        if mod_name.startswith(prefixes):
            sys.modules.pop(mod_name, None)

    # Re-import shared common for logging contextvars etc.
    importlib.import_module("shared.kepler_common")

    h = _Harness(tmp)
    h.patch_http(monkeypatch)

    # Boot lifespan for each FastAPI app inside a shared AsyncExitStack so
    # startup tasks (DB init + seeding) run, and shutdown is deterministic.
    from contextlib import AsyncExitStack
    stack = AsyncExitStack()
    await stack.__aenter__()
    for app in h.apps.values():
        await stack.enter_async_context(app.router.lifespan_context(app))

    try:
        yield h
    finally:
        try:
            await stack.aclose()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)


@pytest_asyncio.fixture
async def auth_client(harness: _Harness) -> AsyncIterator[httpx.AsyncClient]:
    async with harness.client("auth-test") as c:
        yield c


@pytest_asyncio.fixture
async def gateway_client(harness: _Harness) -> AsyncIterator[httpx.AsyncClient]:
    async with harness.client("gateway-test") as c:
        yield c


@pytest_asyncio.fixture
async def mobile_client(harness: _Harness) -> AsyncIterator[httpx.AsyncClient]:
    async with harness.client("mobile-test") as c:
        yield c
