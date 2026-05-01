from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class RuleConfig(BaseModel):
    name: str
    enabled: bool = True
    order: int


class PolicyBundle(BaseModel):
    rules: list[RuleConfig]
    thresholds: dict
    policy_version: str = "1.0"


class RiskConfig(BaseModel):
    signals: dict


def load_policy(path: str | Path) -> PolicyBundle:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return PolicyBundle.model_validate(raw)


def load_risk(path: str | Path) -> RiskConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return RiskConfig.model_validate(raw)
