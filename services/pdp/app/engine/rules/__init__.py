"""Import rule modules so decorators fire and rules register themselves."""

from . import (  # noqa: F401
    action_binding_match,
    agent_active,
    consent_usage,
    registration_window,
    resource_ownership,
    risk_threshold,
    scope_match,
    step_up_required,
    trust_tier,
    user_status,
    velocity_limit,
)
