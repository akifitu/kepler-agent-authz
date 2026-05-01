"""Terminal approval tool. Polls the local simulator's inbox and prompts the
user per pending approval. Used during jury demos.

Usage:
    python -m services.mobile_simulator.app.cli [--once]
"""

from __future__ import annotations

import argparse
import sys
import time

import httpx

from .config import settings


def _render(item: dict) -> None:
    risk_banner = "[HIGH RISK] " if item.get("risk_tier") == "high" else ""
    print(f"\n{risk_banner}Approval request: {item['auth_req_id']}")
    print(f"  agent: {item.get('agent_client_id')}")
    print(f"  scope: {item.get('scope')}")
    if item.get("action"):
        print(f"  action: {item['action']}  resource: {item.get('resource')}")
    if item.get("binding_message"):
        print(f"  message: {item['binding_message']}")


def _prompt(auth_req_id: str) -> str:
    base = f"http://localhost:{settings.port}"
    while True:
        choice = input("  [y]es / [n]o / [s]kip: ").strip().lower()
        if choice in ("y", "yes"):
            r = httpx.post(f"{base}/approvals/{auth_req_id}/approve", timeout=5.0)
            print(f"  → submitted approve ({r.status_code})")
            return "approve"
        if choice in ("n", "no"):
            r = httpx.post(f"{base}/approvals/{auth_req_id}/deny", timeout=5.0)
            print(f"  → submitted deny ({r.status_code})")
            return "deny"
        if choice in ("s", "skip", ""):
            return "skip"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    args = p.parse_args()

    base = f"http://localhost:{settings.port}"
    while True:
        try:
            r = httpx.get(f"{base}/inbox", timeout=3.0)
            items = r.json().get("items", [])
        except Exception as err:
            print(f"[mobile-cli] inbox fetch failed: {err}", file=sys.stderr)
            if args.once:
                return
            time.sleep(2)
            continue

        for item in items:
            _render(item)
            _prompt(item["auth_req_id"])

        if args.once:
            return
        time.sleep(2)


if __name__ == "__main__":
    main()
