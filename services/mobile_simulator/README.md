# Mobile Simulator — Trusted Approval Channel

Stands in for the user's mobile app. Holds a device-bound Ed25519 keypair,
registers the public half with the Auth Server on startup, receives push
notifications, and emits signed approval/deny decisions.

## Endpoints

```
POST /_webhook/push           — Auth Server posts pending approvals here
GET  /inbox                   — list pending approvals
POST /approvals/{id}/approve  — device-sign and forward decision
POST /approvals/{id}/deny     — same, with "deny"
GET  /healthz
```

Also ships a tiny CLI (`python -m services.mobile-simulator.app.cli`) for
terminal-interactive approval during jury demos.
