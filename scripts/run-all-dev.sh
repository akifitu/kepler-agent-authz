#!/usr/bin/env bash
# Launch all five services in the background, stream logs to logs/*.log,
# wait for health, print URLs, and keep the foreground alive until Ctrl+C.

set -euo pipefail

cd "$(dirname "$0")/.."

VENV_PY="${VENV_PY:-.venv/bin/python}"
if [ ! -x "$VENV_PY" ]; then
    echo "venv python not found at $VENV_PY; run: python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'" >&2
    exit 1
fi

mkdir -p logs data data/keys audit/storage
rm -f logs/*.log
rm -f pids/*.pid
mkdir -p pids

ensure_port_free() {
    local port=$1; local name=$2
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN > /dev/null 2>&1; then
        echo "[FAIL] port :$port already in use ($name)" >&2
        lsof -nP -iTCP:"$port" -sTCP:LISTEN >&2 || true
        echo "Hint: stop the old stack first with: bash scripts/stop-all.sh" >&2
        exit 1
    fi
}

start() {
    local name=$1; local module=$2; local port=$3
    echo "[start] $name on :$port"
    AUDIT_LOG_PATH="$(pwd)/audit/storage" \
        "$VENV_PY" -m uvicorn "$module" --port "$port" --host 127.0.0.1 \
        > "logs/$name.log" 2>&1 &
    echo $! > "pids/$name.pid"
}

start_kepler_twin() {
    local name="kepler-twin"
    local port=9000
    echo "[start] $name on :$port"
    local kt_py="kepler-twin/.venv/bin/python"
    if [ ! -x "$kt_py" ]; then
        echo "kepler-twin venv not found at $kt_py; run: (cd kepler-twin && python3 -m venv .venv && .venv/bin/pip install -e .)" >&2
        return 1
    fi
    (
        cd kepler-twin
        "../$kt_py" -m uvicorn app.main:app --port "$port" --host 127.0.0.1 \
            > "../logs/$name.log" 2>&1 &
        echo $! > "../pids/$name.pid"
    )
}

wait_for() {
    local url=$1; local name=$2
    for _ in $(seq 1 40); do
        if curl -fsS "$url" > /dev/null 2>&1; then
            echo "[ready] $name"
            return 0
        fi
        sleep 0.5
    done
    echo "[FAIL] $name did not become healthy: $url" >&2
    tail -20 "logs/$name.log" || true
    return 1
}

cleanup() {
    echo "[stop] stopping services"
    for p in pids/*.pid; do
        [ -f "$p" ] || continue
        pid=$(cat "$p")
        kill "$pid" 2>/dev/null || true
        rm -f "$p"
    done
}

trap cleanup EXIT INT TERM

ensure_port_free 9000 kepler-twin
ensure_port_free 8001 auth
ensure_port_free 8002 pdp
ensure_port_free 8005 mobile
ensure_port_free 8000 gateway

start_kepler_twin
start auth      services.auth_server.app.main:app      8001
start pdp       services.pdp.app.main:app              8002

# Mobile simulator registers its device key against the Auth Server on startup,
# so we must wait for the Auth Server to be healthy before launching it.
# Likewise, the Gateway eagerly fetches JWKS from the Auth Server and talks to
# the PDP, so it should only come up after both are ready.
wait_for http://127.0.0.1:9000/healthz  kepler-twin
wait_for http://127.0.0.1:8001/healthz  auth
wait_for http://127.0.0.1:8002/healthz  pdp

start mobile    services.mobile_simulator.app.main:app 8005
start gateway   services.gateway.app.main:app          8000

wait_for http://127.0.0.1:8005/healthz  mobile
wait_for http://127.0.0.1:8000/healthz  gateway

cat <<EOF

All five services are up:
  Gateway          http://127.0.0.1:8000   (public-facing)
  Auth Server      http://127.0.0.1:8001
  PDP              http://127.0.0.1:8002
  Kepler Twin      http://127.0.0.1:9000   (ITU-style SIS UI + /internal/* API)
  Mobile Sim       http://127.0.0.1:8005

Logs:             ./logs/*.log
Audit:            ./audit/storage/*.jsonl

Press Ctrl+C to stop everything.
EOF

wait
