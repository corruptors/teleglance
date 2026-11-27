#!/usr/bin/env python3
"""TeleGlance local backend (phase 2b).

A tiny stdlib-only HTTP server that runs the TeleGlance pipeline and
serves the result to the glasses app as JSON:

    collector (fixtures, + Bot API when a token is configured)
        -> digest (rule scoring)
        -> gist step (optional LLM via the local seek bridge,
                      rule-based fallback — see teleglance/gist.py)
        -> draft step (rule-based templates — see teleglance/draft.py)
        -> GET /digest

Endpoints:

* ``GET /health``  -> {"ok": true, ...}
* ``GET /digest``  -> the app payload: {source, generated_at, counts,
  queue[]} where each queue item carries the full message text, the
  effective gist (+ gist_source), and a suggested draft (+ draft_source).
  The payload is cached; it is rebuilt when older than
  ``TELEGLANCE_REFRESH_SECONDS`` (default 60) or when ``?refresh=1``
  is passed.

Live mode: if ``TELEGLANCE_BOT_TOKEN`` is set in the environment, each
rebuild also polls the Telegram Bot API (``getUpdates``, via
``teleglance.collector.collect_live`` — the same normalisation the
standalone collector CLI uses) into ``backend/data/bot_store.jsonl``
and merges those records with the fixtures. The token is read from the
environment only; it is never written to disk or logged. A bot only
sees chats it belongs to (phase-1 honest scope note still applies).

Run:  ./backend/run.sh        (or: python3 backend/server.py)
Env:  TELEGLANCE_BACKEND_HOST (default 127.0.0.1)
      TELEGLANCE_BACKEND_PORT (default 8791)
      TELEGLANCE_BOT_TOKEN    (optional; enables the live poll)
      TELEGLANCE_GIST=0       (optional; disables the LLM gist step)
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent  # teleglance/
sys.path.insert(0, str(ROOT))

from teleglance import collector, digest as digest_mod, gist as gist_mod, draft as draft_mod

FIXTURES = ROOT / "fixtures" / "sample_chats.jsonl"
BOT_STORE = Path(__file__).resolve().parent / "data" / "bot_store.jsonl"
REFRESH_SECONDS = float(os.environ.get("TELEGLANCE_REFRESH_SECONDS", "60"))

_cache: dict = {"payload": None, "built_at": 0.0}
_lock = threading.Lock()


def build_payload() -> dict:
    records = collector.load_store(FIXTURES)
    sources = ["fixtures"]

    token = os.environ.get("TELEGLANCE_BOT_TOKEN", "")
    if token:
        try:
            added, skipped = collector.collect_live(token, BOT_STORE)
            print(f"backend: bot poll -> {added} new, {skipped} duplicates",
                  file=sys.stderr)
            seen = {collector.record_key(r) for r in records}
            for rec in collector.load_store(BOT_STORE):
                if collector.record_key(rec) not in seen:
                    records.append(rec)
            sources.append("bot-api")
        except Exception as exc:
            print(f"backend: bot poll failed ({exc}) — fixtures only",
                  file=sys.stderr)

    texts = {(r.get("chat_id"), r.get("message_id")): r.get("text", "")
             for r in records}

    d = digest_mod.build_digest(records)
    gist_mod.enrich_gists(d, texts)
    draft_mod.enrich_drafts(d, texts)
    for item in d["queue"]:
        item["text"] = texts.get((item.get("chat_id"), item.get("message_id")),
                                 item.get("gist", ""))

    return {
        "source": f"TeleGlance backend ({' + '.join(sources)})",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": d["counts"],
        "queue": d["queue"],
    }


def get_payload(force: bool = False) -> dict:
    with _lock:
        stale = time.time() - _cache["built_at"] > REFRESH_SECONDS
        if force or stale or _cache["payload"] is None:
            _cache["payload"] = build_payload()
            _cache["built_at"] = time.time()
        return _cache["payload"]


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, obj: dict, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        # The Even App WebView fetches cross-origin from the simulator /
        # phone host; a local dev backend answers any origin. A deployed
        # backend should pin this to the app origin instead.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # CORS preflight
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path == "/health":
            self._send_json({"ok": True, "service": "teleglance-backend"})
        elif url.path == "/digest":
            force = parse_qs(url.query).get("refresh") == ["1"]
            try:
                self._send_json(get_payload(force=force))
            except Exception as exc:
                self._send_json({"error": f"digest build failed: {exc}"}, 500)
        else:
            self._send_json({"error": "not found"}, 404)

    def log_message(self, fmt: str, *args) -> None:
        print(f"backend: {self.address_string()} {fmt % args}", file=sys.stderr)


def main() -> int:
    host = os.environ.get("TELEGLANCE_BACKEND_HOST", "127.0.0.1")
    port = int(os.environ.get("TELEGLANCE_BACKEND_PORT", "8791"))
    server = ThreadingHTTPServer((host, port), Handler)
    # Listen immediately; warm the digest cache in the background (the
    # first build runs the LLM gist step and can take a while under
    # bridge load). Early /digest calls block on the same build.
    threading.Thread(target=get_payload, kwargs={"force": True},
                     daemon=True).start()
    print(f"backend: listening on http://{host}:{port} "
          f"(GET /digest, GET /health)", file=sys.stderr)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
