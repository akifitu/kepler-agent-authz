"""Unit tests for the bcrypt-backed client-secret hashing helpers."""

from __future__ import annotations

import hashlib
import os

import pytest

from services.auth_server.app.security import (
    hash_client_secret,
    verify_client_secret,
)


def test_hash_and_verify_roundtrip():
    secret = "local-dev-viewer-secret"
    h = hash_client_secret(secret)
    assert h.startswith("$2")  # bcrypt PHC prefix
    assert verify_client_secret(secret, h) is True


def test_hash_is_salted_and_different_each_call():
    secret = "same-secret"
    h1 = hash_client_secret(secret)
    h2 = hash_client_secret(secret)
    assert h1 != h2
    assert verify_client_secret(secret, h1)
    assert verify_client_secret(secret, h2)


def test_verify_wrong_secret_returns_false():
    h = hash_client_secret("correct")
    assert verify_client_secret("wrong", h) is False


def test_verify_empty_inputs_return_false():
    h = hash_client_secret("correct")
    assert verify_client_secret("", h) is False
    assert verify_client_secret("correct", "") is False


def test_hash_rejects_empty_and_non_string():
    with pytest.raises(ValueError):
        hash_client_secret("")
    with pytest.raises(ValueError):
        hash_client_secret(None)  # type: ignore[arg-type]


def test_hash_rejects_secrets_longer_than_72_bytes():
    too_long = "a" * 73
    with pytest.raises(ValueError):
        hash_client_secret(too_long)


def test_legacy_sha256_is_rejected_without_flag(monkeypatch):
    monkeypatch.delenv("KEPLER_AUTH_LEGACY_HASH_OK", raising=False)
    legacy = hashlib.sha256(b"old-secret").hexdigest()
    assert verify_client_secret("old-secret", legacy) is False


def test_legacy_sha256_match_with_flag(monkeypatch):
    monkeypatch.setenv("KEPLER_AUTH_LEGACY_HASH_OK", "1")
    legacy = hashlib.sha256(b"old-secret").hexdigest()
    assert verify_client_secret("old-secret", legacy) is True
    assert verify_client_secret("wrong", legacy) is False


@pytest.mark.parametrize(
    "env_value",
    [
        "0",
        "",
        "true",
        "TRUE",
        "yes",
        "on",
        "  1",  # leading whitespace should not be normalised away
        "1 ",  # trailing whitespace
        "01",
        "11",
        "false",
    ],
)
def test_legacy_sha256_backdoor_only_opens_on_exact_flag_value(monkeypatch, env_value):
    """The backdoor must be closed for every truthy-looking value other than
    the literal string ``"1"``. Using ``== "1"`` instead of a distutils-style
    bool coercion is deliberate; this test locks that invariant in so a
    future refactor to ``bool(os.environ.get(...))`` or
    ``strtobool(...)`` would immediately fail."""
    monkeypatch.setenv("KEPLER_AUTH_LEGACY_HASH_OK", env_value)
    legacy = hashlib.sha256(b"old-secret").hexdigest()
    assert verify_client_secret("old-secret", legacy) is False, (
        f"backdoor unexpectedly opened for KEPLER_AUTH_LEGACY_HASH_OK={env_value!r}"
    )


def test_default_environment_has_backdoor_disabled(monkeypatch):
    """Baseline: a process with no ``KEPLER_AUTH_LEGACY_HASH_OK`` at all
    (the only state a demo or production deployment should ever ship in)
    treats every legacy sha256 hash as an unrecognised hash — i.e. returns
    False. This is the guarantee the hardening doc makes."""
    monkeypatch.delenv("KEPLER_AUTH_LEGACY_HASH_OK", raising=False)
    assert os.environ.get("KEPLER_AUTH_LEGACY_HASH_OK") is None
    legacy = hashlib.sha256(b"any-secret").hexdigest()
    assert verify_client_secret("any-secret", legacy) is False


def test_verify_handles_malformed_hash():
    # Not bcrypt, not a 64-char hex sha256 — must not raise, just return False.
    assert verify_client_secret("anything", "not-a-hash") is False
