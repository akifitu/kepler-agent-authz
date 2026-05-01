"""Fixtures for PDP unit tests.

The PDP unit tests work *without* the full in-process service harness:
they exercise the evaluator and individual rule functions against raw
decision contexts. The goal is to keep these fast (<100 ms) and
dependency-free so they run on every commit, even when the Gateway /
Auth Server can't boot.

We install minimal env vars before importing the PDP so its module-level
``runtime.py`` can load the real policy bundle (``config/policies/default.yaml``).
"""

from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest


def _setup_env() -> None:
    # Point at the repo's shipped YAML so we actually exercise the
    # policy rule order tests will be asserting against.
    repo_root = Path(__file__).resolve().parents[2]
    os.environ.setdefault(
        "PDP_POLICY_FILE_PATH", str(repo_root / "config" / "policies" / "default.yaml")
    )
    os.environ.setdefault(
        "PDP_RISK_CONFIG_PATH", str(repo_root / "config" / "risk-signals.yaml")
    )
    os.environ.setdefault(
        "AUDIT_LOG_PATH", str(repo_root / ".pytest-cache-audit")
    )
    os.environ.setdefault("LOG_LEVEL", "WARNING")


_setup_env()


@pytest.fixture
def valid_context() -> dict[str, Any]:
    """A context that — absent tampering — every rule permits.

    Individual test cases clone this and mutate only the fields they are
    exercising. This keeps each test focused on one policy rule at a
    time and avoids cross-contamination through a shared mutable dict.
    """
    return deepcopy(_BASE_CONTEXT)


_BASE_CONTEXT: dict[str, Any] = {
    "subject": {
        "type": "user",
        "id": "user-alice",
        "properties": {
            "status": "active",
            "kepler_student_id": "090220101",
        },
    },
    "actor": {
        "type": "agent",
        "id": "agent-schedule-viewer",
        "properties": {
            "trust_tier": "tier1",
            "is_active": True,
            "risk_tier_cap": "low",
            "version": "0.1.0",
            "model": "stub",
        },
    },
    "action": {
        "name": "schedule.read",
        "properties": {
            "risk_tier": "low",
            "required_scope": "schedule.read",
            "min_trust_tier": "tier1",
            "requires_action_binding": False,
        },
    },
    "resource": {
        "type": "schedule",
        "id": "schedule:090220101",
        "properties": {"student_id": "090220101"},
    },
    "context": {
        "request_id": "rid-test",
        "ip": "127.0.0.1",
        "user_agent": "pytest",
        "ts": "2026-04-17T12:00:00Z",
        "step_up_satisfied": False,
        "token": {
            "jti": "tok-1",
            "consent_id": "consent-1",
            "scope": ["schedule.read"],
            "action": None,
            "resource": None,
            "approval_id": None,
            "max_uses": 10,
            "risk_tier": "low",
            "exp": 9999999999,
        },
        "consent_state": {
            "consent_id": "consent-1",
            "status": "active",
            "current_uses": 0,
            "max_uses": 10,
            "expires_at": "2099-01-01T00:00:00Z",
        },
        "risk_signals": {
            "unusual_hour": False,
            "high_velocity": False,
            "velocity_count": 1,
            "new_device": False,
            "replay_suspected": False,
        },
    },
}
