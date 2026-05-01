"""Static additive risk scoring. Config is loaded at startup; this module
reads from a cached RiskConfig instance exposed via runtime.
"""

from __future__ import annotations

from typing import Any


_CONFIG: dict[str, Any] = {}


def install(config: dict[str, Any]) -> None:
    _CONFIG.clear()
    _CONFIG.update(config)


def score(signals: dict[str, Any]) -> float:
    """Simple additive score bounded at 1.0."""
    cfg = _CONFIG or {}
    total = 0.0
    if bool(signals.get("new_device")) and "new_device" in cfg:
        total += float(cfg["new_device"].get("score", 0))
    if bool(signals.get("unusual_hour")) and "unusual_hour" in cfg:
        total += float(cfg["unusual_hour"].get("score", 0))
    if bool(signals.get("high_velocity")) and "high_velocity" in cfg:
        total += float(cfg["high_velocity"].get("score", 0))
    if bool(signals.get("cross_resource_pattern")) and "cross_resource_pattern" in cfg:
        total += float(cfg["cross_resource_pattern"].get("score", 0))
    if bool(signals.get("replay_suspected")) and "replay_suspected" in cfg:
        total += float(cfg["replay_suspected"].get("score", 0))
    return min(total, 1.0)
