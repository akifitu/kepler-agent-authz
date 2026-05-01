"""Loader for contracts/action-catalog.yaml.

Gateway uses this to resolve action_name → Kepler endpoint + risk_tier.
PDP uses this to enrich the decision context (min_trust_tier, etc.).
Auth Server uses this to validate requested scopes against allowed scopes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class ActionSpec(BaseModel):
    name: str
    description: str
    required_scope: str
    risk_tier: Literal["low", "high"]
    kepler_method: Literal["GET", "POST", "PUT", "DELETE"]
    kepler_path: str
    # Optional translation from agent↔gateway resource field names (e.g.
    # ``student_id``, ``course_id``) to Kepler Twin body field names
    # (``student_number``, ``crn``). Only applied to POST/PUT JSON bodies.
    kepler_body_mapping: dict[str, str] | None = None
    resource_type: str
    default_ttl_seconds: int
    default_max_uses: int
    requires_action_binding: bool
    min_trust_tier: str


class ActionCatalog(BaseModel):
    version: str
    actions: dict[str, ActionSpec] = Field(default_factory=dict)

    def get(self, name: str) -> ActionSpec | None:
        return self.actions.get(name)

    def list_names(self) -> list[str]:
        return sorted(self.actions.keys())


def load_catalog(path: str | Path) -> ActionCatalog:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    actions: dict[str, ActionSpec] = {}
    for name, spec in (raw.get("actions") or {}).items():
        actions[name] = ActionSpec(name=name, **spec)
    return ActionCatalog(version=raw.get("version", "unknown"), actions=actions)


def default_catalog_path() -> Path:
    """Default on-disk location of the action catalog when running from repo root."""
    return Path(__file__).resolve().parents[2] / "contracts" / "action-catalog.yaml"
