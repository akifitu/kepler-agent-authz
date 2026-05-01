"""Ensure the error code constants are stable, unique and well-formed.

The Gateway and mobile simulator switch on these literals, so a typo or an
accidental collision would cause silent behaviour drift.
"""

from __future__ import annotations

import re

from services.auth_server.app import errors


def test_error_codes_are_snake_case():
    pattern = re.compile(r"^[a-z][a-z0-9_]*$")
    for name, value in vars(errors).items():
        if name.startswith("_") or not isinstance(value, str):
            continue
        assert pattern.match(value), f"{name}={value!r} is not snake_case"


def test_error_codes_are_unique():
    values = [v for n, v in vars(errors).items() if not n.startswith("_") and isinstance(v, str)]
    assert len(values) == len(set(values)), "duplicate error code string"


def test_known_codes_present():
    # A small sampled set of codes the Gateway and mobile simulator switch on.
    for required in (
        "invalid_client",
        "invalid_grant",
        "approval_already_consumed",
        "authorization_pending",
        "agent_not_allowed_high_risk",
        "service_token_invalid",
        "admin_token_invalid",
        "consent_exhausted",
        "device_not_bound_to_user",
        "bad_signature",
    ):
        assert required in vars(errors).values()
