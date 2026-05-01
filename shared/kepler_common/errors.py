"""Canonical error types + OAuth 2.0 error code mapping."""

from __future__ import annotations


class KeplerAuthzError(Exception):
    oauth_code: str = "invalid_request"
    http_status: int = 400

    def __init__(self, message: str, reason_code: str | None = None):
        super().__init__(message)
        self.message = message
        self.reason_code = reason_code or self.oauth_code


class TokenInvalidError(KeplerAuthzError):
    oauth_code = "invalid_token"
    http_status = 401


class TokenExpiredError(TokenInvalidError):
    def __init__(self, message: str = "Token expired"):
        super().__init__(message, reason_code="token.expired")


class ConsentRevokedError(KeplerAuthzError):
    oauth_code = "invalid_token"
    http_status = 401


class ScopeInsufficientError(KeplerAuthzError):
    oauth_code = "insufficient_scope"
    http_status = 403


class PolicyDeniedError(KeplerAuthzError):
    oauth_code = "access_denied"
    http_status = 403


class ApprovalPendingError(KeplerAuthzError):
    oauth_code = "authorization_pending"
    http_status = 400


class ApprovalExpiredError(KeplerAuthzError):
    oauth_code = "expired_token"
    http_status = 400
