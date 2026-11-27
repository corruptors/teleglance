#!/usr/bin/env python3
"""Prepare the app's bundled data file (the offline fallback snapshot).

Reads the phase-1 pipeline output (../../output/digest.json) and joins
each queue item with the full message text from the phase-1 message
store (../../data/messages.jsonl), keyed by (chat_id, message_id).
Writes ../src/data.json, which the TypeScript app imports statically.

Phase 2b wired the app to fetch its digest from the local backend
(../../backend/server.py); this snapshot remains as the fallback the
app uses when the backend is unreachable, so the glasses never show an
empty queue.

Usage: python3 scripts/prepare_data.py
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent  # teleglance/
DIGEST = ROOT / "output" / "digest.json"
STORE = ROOT / "data" / "messages.jsonl"
OUT = HERE.parent / "src" / "data.json"


def main() -> None:
    digest = json.loads(DIGEST.read_text(encoding="utf-8"))
    texts = {}
    for line in STORE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        msg = json.loads(line)
        texts[(msg["chat_id"], msg["message_id"])] = msg.get("text", "")

    queue = []
    for item in digest["queue"]:
        text = texts.get((item["chat_id"], item["message_id"]), item["gist"])
        queue.append({**item, "text": text})

    data = {
        "source": "phase-1 digest (fixtures demo run, 2026-11-23) — static snapshot for phase 2a",
        "counts": digest["counts"],
        "queue": queue,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT} with {len(queue)} queue items")


if __name__ == "__main__":
    main()
