# Evaluation Plan

This PoC is evaluated via adversarial scenarios, not throughput benchmarks.
Each scenario below maps to a test in `tests/e2e/` and to a line in the
threat model.

| # | Scenario | Expected result | Test file | Threat covered |
| - | - | - | - | - |
| S1 | Honest agent, low-risk read with valid consent | 200 + Kepler payload | `test_low_risk_happy_path.py` | baseline |
| S2 | Request without bearer token | 401 `missing_token` | `test_missing_token.py` | T1 |
| S3 | Token scoped to schedule.read tries course.add | 403 `scope.insufficient` | `test_scope_escalation.py` | T4 |
| S4 | Alice's token accesses Bob's schedule | 403 `resource.cross_user_access` | `test_cross_user_access.py` | T5 |
| S5 | High-risk course.add with action-bound token, first attempt | 200; consent exhausted | `test_high_risk_course_add.py` | baseline high-risk |
| S6 | Replay same action-bound token for a second course.add | 403 `consent.exhausted` | `test_high_risk_course_add.py` | T7 |
| S7 | Action-bound token for CS301 used against CS302 | 403 `action_binding.resource_mismatch` | `test_action_binding_mismatch.py` | T6 |
| S8 | User denies the approval on mobile | 400 `access_denied` | `test_mobile_deny.py` | T8 / user control |
| S9 | Consent revoked mid-lifecycle | 401 `consent.revoked` | `test_revoked_consent.py` | T3 |
| S10 | Full audit chain for one request_id | All 5 services contribute; `sub` vs `act.sub` distinguishable | `test_audit_chain.py` | auditability |

## Ablation experiments (for the thesis chapter)

Disable rules in `config/policies/default.yaml` one at a time and re-run the
suite to show which scenario each rule blocks.

Example:

```yaml
rules:
  - name: resource_ownership
    enabled: false   # S4 now succeeds; everything else still passes.
```

## Out-of-scope

No p99 latency, no load tests. This is a protocol/PoC evaluation, not a
performance evaluation.
