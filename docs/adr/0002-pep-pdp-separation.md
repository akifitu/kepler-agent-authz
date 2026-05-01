# ADR-0002: Hard PEP/PDP Separation

Status: Accepted
Date: 2025-10

## Context

The thesis argues that "agent authorization cannot be an ad-hoc check buried
inside application handlers." NIST SP 800-162 (ABAC) formalizes the split
between the *Policy Enforcement Point* (where the decision is applied) and
the *Policy Decision Point* (where the decision is made).

## Decision

We keep the Gateway (PEP) and PDP as two separate processes communicating via
an AuthZEN-aligned decision contract.

- Gateway handles: JWT format/signature, `exp`/`nbf`/`aud`, introspection,
  context enrichment, Kepler proxying, obligation execution, audit.
- PDP handles: rule evaluation, deny-by-default, policy versioning.
- PDP is stateless: no DB. All state mutation is delegated back to the
  Gateway via AuthZEN obligations (`consent.consume`).

## Consequences

- Policies can be reviewed, tested and replaced without touching enforcement.
- Ablation testing for the thesis is trivial: disable a rule in
  `config/policies/default.yaml` and re-run the scenario.
- One extra internal hop per action. Acceptable for a university SIS; not
  acceptable for ms-critical APIs (but that isn't our target class).
