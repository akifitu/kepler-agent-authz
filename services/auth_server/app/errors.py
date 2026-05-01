"""Centralized error code constants used by the Auth Server HTTP surface.

We expose these as short, stable, snake_case strings so clients (agents, the
Gateway, and the mobile app) can switch on them without parsing free-form
messages. Grouped by endpoint family for quick discovery.
"""

from __future__ import annotations

# --- Client authentication (RFC 6749 §5.2-flavored) ---
INVALID_CLIENT = "invalid_client"
INVALID_SCOPE = "invalid_scope"
SCOPE_NOT_ALLOWED = "scope_not_allowed"

# --- CIBA / token exchange ---
UNKNOWN_USER = "unknown_user"
UNKNOWN_ACTION = "unknown_action"
RESOURCE_REQUIRED = "resource_required_for_high_risk"
AGENT_NOT_ALLOWED_HIGH_RISK = "agent_not_allowed_high_risk"
AUTHORIZATION_PENDING = "authorization_pending"
ACCESS_DENIED = "access_denied"
EXPIRED_TOKEN = "expired_token"
INVALID_GRANT = "invalid_grant"
APPROVAL_ALREADY_CONSUMED = "approval_already_consumed"

# --- Introspection / revoke ---
MISSING_JTI = "missing_jti"
INVALID_TOKEN = "invalid_token"

# --- Consents ---
CONSENT_NOT_FOUND = "consent_not_found"
CONSENT_EXHAUSTED = "consent_exhausted"
CONSENT_INACTIVE = "consent_inactive"

# --- Mobile approval ---
APPROVAL_NOT_FOUND = "approval_not_found"
APPROVAL_NOT_PENDING = "approval_not_pending"
INVALID_DECISION = "invalid_decision"
DEVICE_NOT_BOUND = "device_not_bound_to_user"
DEVICE_INACTIVE = "device_inactive"
BAD_SIGNATURE = "bad_signature"
MOBILE_INVALID_CREDENTIALS = "mobile_invalid_credentials"
MOBILE_SESSION_INVALID = "mobile_session_invalid"
MOBILE_SESSION_EXPIRED = "mobile_session_expired"
MOBILE_SESSION_REVOKED = "mobile_session_revoked"

# --- Admin / internal ---
USER_NOT_FOUND = "user_not_found"
AGENT_NOT_FOUND = "agent_not_found"
EMAIL_TAKEN = "email_taken"
CLIENT_ID_TAKEN = "client_id_taken"
SERVICE_TOKEN_INVALID = "service_token_invalid"
ADMIN_TOKEN_INVALID = "admin_token_invalid"
