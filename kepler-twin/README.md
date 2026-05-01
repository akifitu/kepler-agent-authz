# Kepler Twin — ITU-style Student Information System (mock)

A standalone web app that mimics the look and feel of the university's real
SIS. Used as the downstream resource server for the agent authorization
thesis. It is the **only** Kepler surface in the project (the earlier
`services/kepler` mock has been removed); the Gateway proxies all approved
agent actions here via the `/internal/*` service-to-service API.

## Scope (step 1)

- Student login / logout (username = student number + password)
- View enrolled courses for the active semester (`show.program`)
- Add a course by CRN (`course.add`)
- Drop a course by CRN (`course.drop`)

## Endpoints

Every write and read has a plain JSON endpoint under `/api/...` so the
Gateway (in the other stack) can call this system directly. The HTML pages
under `/ui/...` are rendered with Jinja2 and consume the same API.

More will be listed in the next steps as endpoints are wired up.

## Run

```
cd kepler-twin
python -m venv .venv
.venv/bin/pip install -e .
.venv/bin/uvicorn app.main:app --reload --port 9000
```
