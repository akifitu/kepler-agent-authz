"""Reconstruct a delegation chain from all audit JSONL files by request_id.

Usage:
    python -m scripts.read_audit                         # last 20 events across services
    python -m scripts.read_audit --request-id <uuid>     # follow one request end-to-end
    python -m scripts.read_audit --user user-alice       # filter by subject
    python -m scripts.read_audit --agent agent-xyz       # filter by actor

Events are merged and sorted by timestamp.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _iter_lines(folder: Path):
    for p in sorted(folder.glob("*.jsonl")):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def _match(ev: dict[str, Any], *, request_id, user, agent) -> bool:
    if request_id and ev.get("request_id") != request_id:
        return False
    if user and (ev.get("subject") or {}).get("user_id") != user:
        return False
    if agent and (ev.get("actor") or {}).get("agent_client_id") != agent:
        return False
    return True


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default="./audit/storage")
    p.add_argument("--request-id")
    p.add_argument("--user")
    p.add_argument("--agent")
    p.add_argument("--limit", type=int, default=50)
    args = p.parse_args()

    folder = Path(args.dir)
    events = [
        ev for ev in _iter_lines(folder)
        if _match(ev, request_id=args.request_id, user=args.user, agent=args.agent)
    ]
    events.sort(key=lambda e: e.get("ts", ""))
    events = events[-args.limit :]
    for ev in events:
        actor = (ev.get("actor") or {}).get("agent_client_id") or "-"
        subj = (ev.get("subject") or {}).get("user_id") or "-"
        decision = ev.get("decision") or "-"
        reasons = ",".join(ev.get("reasons") or [])
        print(
            f"{ev['ts']}  {ev['service']:<18}  {ev['event_type']:<30}  "
            f"rid={ev['request_id'][:8]}  user={subj}  agent={actor}  "
            f"action={ev.get('action') or '-'}  decision={decision}  reasons={reasons}"
        )


if __name__ == "__main__":
    main()
