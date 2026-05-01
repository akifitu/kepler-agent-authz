"""PDP HTTP-boundary models.

These are pydantic models deliberately kept thin:
- validation-only at the edge;
- rule functions continue to operate on ``model_dump()`` dicts so adding a
  new signal does not require touching every rule file.

Decision semantics
------------------
The PDP emits exactly one of three decisions:

* ``permit``   — the action is authorised and the Gateway may execute it;
                 any obligations on the result must be discharged.
* ``deny``     — the action is rejected; the Gateway returns 403.
* ``step_up``  — the action is otherwise permissible but contextual risk
                 demands a fresh, resource-bound user approval. The
                 Gateway issues a CIBA challenge; it does NOT execute the
                 action. ``step_up`` is *not* a weaker permit.

Top-level explanation fields
----------------------------
``policy_name`` names the rule that decided the outcome (e.g. the first
deny rule to trigger, the rule that raised step-up, or ``permit_default``
when every enabled rule passed). ``reason`` is a single human-readable
sentence attached to that rule; it is what the thesis defence prints next
to the decision. The machine-readable ``reasons[]`` array is retained
verbatim for the Gateway / audit pipeline.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    # We accept extra fields from the Gateway (forward-compat), but we do
    # not silently rename them — a field we actually care about must be
    # declared here so IDE / tests catch drift early.
    model_config = ConfigDict(extra="allow")


class SubjectRef(_Strict):
    type: Literal["user"] = "user"
    id: str = Field(..., min_length=1)
    properties: dict[str, Any] = Field(default_factory=dict)


class ActorRef(_Strict):
    type: Literal["agent"] = "agent"
    id: str = Field(..., min_length=1)
    properties: dict[str, Any] = Field(default_factory=dict)


class ActionRef(_Strict):
    name: str = Field(..., min_length=1)
    properties: dict[str, Any] = Field(default_factory=dict)


class ResourceRef(_Strict):
    type: str = ""
    id: str = ""
    properties: dict[str, Any] = Field(default_factory=dict)


class TokenClaims(_Strict):
    # Everything we need to reason about binding / scope / single-use. No
    # signing material ever crosses the Gateway → PDP boundary; by the
    # time we see the claims they have already been cryptographically
    # validated upstream.
    jti: str | None = None
    consent_id: str | None = None
    scope: list[str] = Field(default_factory=list)
    action: str | None = None
    resource: dict[str, Any] | None = None
    approval_id: str | None = None
    max_uses: int | None = None
    risk_tier: str | None = None
    exp: int | None = None


class DecisionContext(_Strict):
    request_id: str | None = None
    ip: str | None = None
    user_agent: str | None = None
    ts: str | None = None
    # Computed by the Gateway's step-up binding checker against the live
    # approval record on the Auth Server. PDP trusts but verifies via the
    # step_up_required rule.
    step_up_satisfied: bool = False
    token: TokenClaims = Field(default_factory=TokenClaims)
    consent_state: dict[str, Any] = Field(default_factory=dict)
    risk_signals: dict[str, Any] = Field(default_factory=dict)


class DecisionRequest(_Strict):
    subject: SubjectRef
    actor: ActorRef
    action: ActionRef
    resource: ResourceRef
    context: DecisionContext


class Obligation(_Strict):
    id: str
    params: dict[str, Any] = Field(default_factory=dict)


class DecisionMetadata(_Strict):
    evaluator_version: str = "1.0"
    policy_version: str = "1.0"
    elapsed_ms: float = 0.0
    terminated_by: str | None = None
    step_up_reasons: list[str] = Field(default_factory=list)


class DecisionResult(_Strict):
    decision: Literal["permit", "deny", "step_up"]
    # policy_name is the single rule that produced the final decision.
    # It is the primary field academic reviewers / thesis defence should
    # look at to answer "which policy decided this?".
    policy_name: str
    # Human-readable Turkish sentence for the decision. Not meant for
    # programmatic consumption — use ``reasons[]`` for that.
    reason: str
    reasons: list[str] = Field(default_factory=list)
    obligations: list[Obligation] = Field(default_factory=list)
    metadata: DecisionMetadata = Field(default_factory=DecisionMetadata)
