# Kepler Twin — Gateway Integration Contract

This document describes the **service-to-service surface** that Kepler Twin
exposes to the Gateway (PEP) in the agent authorization infrastructure.

Kepler Twin is the mock university SIS that plays the role of the protected
resource server. End-users interact with Kepler Twin through its session-based
UI/API; **agents never do**. Agent-originated actions are always routed
through the Gateway, which — after successful authorization at the
Auth Server and an `allow` decision from the PDP — calls the endpoints below.

---

## Trust model

* Kepler Twin has two disjoint authentication surfaces:
  1. **User surface** (`/ui/*`, `/api/auth/*`, and legacy `/api/*` endpoints):
     protected by a Starlette session cookie (`kepler_twin_sid`). Used only
     by human students logging in with their student number + password.
  2. **Service surface** (`/internal/*`): protected by a shared secret
     supplied in the `X-Service-Token` request header. Used only by the
     Gateway. **No session cookie is required or honored here.**
* The shared secret is read from the `KEPLER_TWIN_SERVICE_TOKEN` environment
  variable (see `app/config.py`). It is compared with `hmac.compare_digest`
  to avoid timing-oracle leaks.
* Kepler Twin does **not** validate JWTs, scopes, consent records, or
  step-up approvals. Those are the Auth Server's and the PDP's concerns.
  By the time a request arrives at `/internal/*`, the Gateway has already
  asserted that the caller is permitted to perform the requested action on
  behalf of the named student.
* Principle of **delegation, not impersonation**: the Gateway forwards the
  *subject's* `student_number` as a request parameter; it never replays a
  user session. The Gateway's own audit log records the agent, the user,
  the token, and the action — Kepler Twin only logs the `student_number`.

---

## Action → endpoint map

| Agent action   | HTTP method | Endpoint                                   | Risk tier |
|----------------|-------------|--------------------------------------------|-----------|
| `show.program` | `GET`       | `/internal/schedule/{student_number}`      | low       |
| `course.search`| `GET`       | `/internal/courses` and `/internal/courses/{crn}` | low |
| `course.add`   | `POST`      | `/internal/enrollments`                    | high      |
| `course.drop`  | `DELETE`    | `/internal/enrollments/{student_number}/{crn}` | high  |

Additionally, the PDP consumes:

| PDP input              | Endpoint                          |
|------------------------|-----------------------------------|
| Registration-period    | `GET /api/registration-period` (no auth) **and** `GET /internal/registration-period` (service token) |

The PDP is expected to query the registration-period endpoint when it
evaluates `course.add` / `course.drop` to decide whether the semester is
currently accepting write operations.

---

## Authentication header

All `/internal/*` endpoints require:

```http
X-Service-Token: <shared secret>
```

Response codes:

* `401 invalid_service_token` — header missing or value incorrect.
* `503 service_token_not_configured` — the server was started without a
  shared secret configured (guarded by config default, but explicit).

---

## Endpoint reference

### `GET /internal/schedule/{student_number}`

Returns the student's enrolled courses for the active semester.

**Sample request**
```http
GET /internal/schedule/090220101
X-Service-Token: ...
```

**Sample response (200)**
```json
{
  "student_number": "090220101",
  "full_name": "Demo Alice",
  "semester": "2025-2026 Bahar",
  "items": [
    {
      "crn": "22026",
      "course_code": "EHB",
      "course_number": "420E",
      "title": "Artificial Neural Networks",
      "instructor": "İsa Yıldırım",
      "credits": 3,
      "day": "Cuma",
      "time_start": "14:00",
      "time_end": "16:59",
      "building": "EEB",
      "room": "6309",
      "semester": "2025-2026 Bahar"
    }
  ]
}
```

**Errors** — `404 student_not_found`.

---

### `GET /internal/courses`

Search the catalog. All parameters are optional and combine with `AND`.

| Query param   | Meaning                                                      |
|---------------|--------------------------------------------------------------|
| `q`           | Case-insensitive substring search over title / code / instructor / CRN |
| `department`  | Exact match on department code (e.g. `EHB`, `EEF`, `MAT`)   |
| `semester`    | Exact match on semester string (e.g. `2025-2026 Bahar`)     |

**Sample response (200)**
```json
{ "items": [ { "crn": "...", "course_code": "...", "...": "..." } ] }
```

### `GET /internal/courses/{crn}`

Return a single course by CRN.

**Errors** — `404 course_not_found`.

---

### `POST /internal/enrollments`  *(high-risk write)*

Enroll a student in a course. This is the concrete realization of the
`course.add` agent action.

**Body**
```json
{ "student_number": "090220101", "crn": "22007" }
```

**Preconditions checked by Kepler Twin**
1. Registration period is active.
2. Student exists.
3. Course exists and belongs to the active semester.
4. Student is not already enrolled.
5. Course has remaining capacity.
6. Student's total credits after enrollment ≤ `max_credits`.
7. No day/time overlap with other courses the student is enrolled in.

**Success (201)**
```json
{
  "status": "ok",
  "student_number": "090220101",
  "crn": "22007",
  "course_code": "EHB",
  "course_number": "322E",
  "title": "Digital Electronic Circuits"
}
```

**Error detail codes**
`registration_period_closed`, `no_active_registration_period`,
`student_not_found`, `course_not_found`,
`course_not_in_active_semester`, `already_enrolled`, `course_full`,
`credit_limit_exceeded`, `time_conflict_with_<crn>`.

The Gateway should surface these codes back to the PDP / audit log so that
thesis evaluation scenarios (S1–S10) can distinguish Kepler-side
rejections from PDP-side denies.

---

### `DELETE /internal/enrollments/{student_number}/{crn}`  *(high-risk write)*

Drop a student's enrollment.

**Preconditions**
1. Registration period is active.
2. An enrollment record exists for `(student_number, crn)`.

**Success (200)**
```json
{ "status": "ok", "student_number": "090220101", "crn": "22026" }
```

**Error detail codes**
`registration_period_closed`, `no_active_registration_period`,
`enrollment_not_found`.

---

### `GET /api/registration-period`  (and mirror at `/internal/registration-period`)

Non-raising view of the current registration state, intended for PDP
reasoning.

**Sample response — open**
```json
{
  "status": "open",
  "semester": "2025-2026 Bahar",
  "starts_at": "2026-02-01T00:00:00",
  "ends_at": "2026-09-30T23:59:59",
  "server_time": "2026-04-17T11:22:33.456789"
}
```

**Sample response — closed**
```json
{
  "status": "closed",
  "semester": "2025-2026 Bahar",
  "starts_at": "...",
  "ends_at": "...",
  "server_time": "..."
}
```

---

## Why two surfaces?

This split directly enforces thesis invariant **PEP/PDP separation** and
**no direct agent access**:

* End-users authenticate with passwords + sessions. Their credentials
  never leave Kepler Twin's UI router.
* Agents authenticate at the Auth Server, receive delegated tokens, and
  reach Kepler *only* via the Gateway. Kepler Twin's `/internal/*` surface
  is cryptographically indistinguishable from a trusted internal caller
  regardless of which agent is on the other side of the Gateway.
* An agent that obtains a student's session cookie through an unrelated
  attack still cannot reach `/internal/*` (no shared secret), and a rogue
  service with the shared secret still cannot act without a valid token
  because the *Gateway* is the sole legitimate possessor of the secret
  and refuses to forward without a PDP `allow`.

---

## Configuration

Environment variables:

| Variable                        | Default                         | Notes                        |
|---------------------------------|---------------------------------|------------------------------|
| `KEPLER_TWIN_PORT`              | `9000`                          | HTTP listen port             |
| `KEPLER_TWIN_SERVICE_TOKEN`     | `dev-service-token-change-me`   | **must be overridden** in any real run |
| `KEPLER_TWIN_SESSION_SECRET`    | `dev-only-change-me`            | Cookie MAC key for UI        |
| `KEPLER_TWIN_DB_PATH`           | `./kepler_twin.sqlite3`         | SQLite file                  |
| `KEPLER_TWIN_SEED_PATH`         | `./app/data/seed.yaml`          | Seed file path               |

For local development the Gateway should export the same `KEPLER_TWIN_SERVICE_TOKEN`
and attach it as `X-Service-Token` on every outbound call.
