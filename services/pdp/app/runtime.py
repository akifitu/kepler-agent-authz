"""PDP runtime singletons.

The PDP deliberately holds NO writable state at module level — no audit
writer, no counters, no caches. Every decision is a pure function of the
request body. Consequently a restart of the PDP process does not lose
any "history" and two PDP replicas behind a load balancer produce the
same answer for the same input.
"""

from __future__ import annotations

from .config import settings
from .engine import rules as _rules  # noqa: F401  (trigger rule registration)
from .engine.evaluator import Evaluator
from .policies.loader import load_policy, load_risk
from .risk.signals import install as install_risk_cfg

policy = load_policy(settings.policy_file_path)
_risk_cfg = load_risk(settings.risk_config_path)
install_risk_cfg(_risk_cfg.signals)

evaluator = Evaluator(policy)
