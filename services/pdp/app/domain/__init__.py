"""Typed request/response models for the PDP HTTP surface.

The PDP otherwise operates on raw dicts (rules are written against the
AuthZEN-style context for flexibility). These pydantic models sit ONLY at
the HTTP boundary so the Gateway cannot silently send a malformed context
— any drift in the Gateway → PDP contract fails loudly here instead of
producing a "permit" that happened to survive because a field was missing.
"""

from .schema import (
    ActionRef,
    ActorRef,
    DecisionContext,
    DecisionMetadata,
    DecisionRequest,
    DecisionResult,
    Obligation,
    ResourceRef,
    SubjectRef,
    TokenClaims,
)

__all__ = [
    "ActionRef",
    "ActorRef",
    "DecisionContext",
    "DecisionMetadata",
    "DecisionRequest",
    "DecisionResult",
    "Obligation",
    "ResourceRef",
    "SubjectRef",
    "TokenClaims",
]
