"""TeleGlance LLM gist step (phase 2b, optional).

The phase-1 digest gives every item a rule-based one-line gist
(``digest.make_gist``: first sentence, length-capped). That stays the
auditable floor. This step optionally upgrades the gist of each
"need you" item with an LLM-written one-liner, routed through the local
seek bridge (an Anthropic-style proxy on this machine — the same base
URL and dummy bearer token the Claude Code launcher uses; the bridge
holds the real upstream credential, no real key exists in this repo).

Contract:

* One gist per ``needs_reply`` queue item. FYI items keep the rule gist.
* The gist must fit the glasses list: hard cap of ``GIST_BYTE_MAX``
  (63 UTF-8 bytes — the firmware list-item limit measured in phase 2a),
  enforced here on a code-point boundary; the app truncates the full
  list line (marker + sender + gist) to the same budget again.
* Any failure — bridge down, timeout, empty or malformed reply — falls
  back to the rule-based gist and is logged. The pipeline never blocks
  on the LLM.

Config (environment):

* ``TELEGLANCE_GIST=0`` disables the step entirely.
* ``TELEGLANCE_BRIDGE_URL`` (default ``http://127.0.0.1:18923``)
* ``TELEGLANCE_BRIDGE_MODEL`` (default ``deepseek-v4.1-flash-free``,
  the bridge's current upstream model)
* ``TELEGLANCE_BRIDGE_TIMEOUT`` seconds per call (default 60). Each
  item gets one retry: the bridge is shared on this machine and a
  transient timeout/503 is common under load.

Each queue item gains ``gist_source`` (``"llm"`` or ``"rules"``); the
original rule gist is preserved on ``gist_rules`` when the LLM wins.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

GIST_BYTE_MAX = 63

_SYSTEM = (
    "You write one-line gists for a smart-glasses inbox triage display. "
    "Reply with ONLY the gist: one line, at most 45 characters, no "
    "quotes, no trailing full stop. Capture what the sender wants from "
    "the reader, or what changed. No preamble, no explanation."
)


def _log(msg: str) -> None:
    print(f"gist: {msg}", file=sys.stderr)


def truncate_bytes(s: str, max_bytes: int) -> str:
    """Truncate to at most max_bytes UTF-8 bytes, on a code-point boundary."""
    raw = s.encode("utf-8")
    if len(raw) <= max_bytes:
        return s
    budget = max_bytes - len("…".encode("utf-8"))
    out = ""
    used = 0
    for ch in s:
        n = len(ch.encode("utf-8"))
        if used + n > budget:
            break
        out += ch
        used += n
    return out + "…"


def _clean(raw: str) -> str:
    """Reduce a model reply to a single clean gist line (or '')."""
    line = raw.strip().splitlines()[0] if raw.strip() else ""
    line = line.strip().strip('"').strip("'").strip()
    line = " ".join(line.split())
    return line


def llm_gist(text: str, sender: str, *, bridge_url: str, model: str,
             timeout: float) -> str:
    """One LLM gist via the seek bridge (Anthropic Messages shape)."""
    payload = {
        "model": model,
        "max_tokens": 40,
        "system": _SYSTEM,
        "messages": [{
            "role": "user",
            "content": f"Sender: {sender}\nMessage: {text}",
        }],
    }
    req = urllib.request.Request(
        bridge_url.rstrip("/") + "/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer seek-bridge-dummy",
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    parts = [b.get("text", "") for b in body.get("content", [])
             if b.get("type") == "text"]
    gist = _clean(" ".join(parts))
    if not gist:
        raise ValueError("empty gist from bridge")
    return truncate_bytes(gist, GIST_BYTE_MAX)


def enrich_gists(digest: dict, texts: dict | None = None) -> dict:
    """Upgrade needs_reply gists in a digest dict, in place.

    ``texts`` maps (chat_id, message_id) -> full message text; when it
    is absent the rule gist itself is used as the LLM input.
    """
    if os.environ.get("TELEGLANCE_GIST", "1") == "0":
        _log("disabled via TELEGLANCE_GIST=0 — rule gists kept")
        for item in digest.get("queue", []):
            item.setdefault("gist_source", "rules")
        return digest

    bridge_url = os.environ.get("TELEGLANCE_BRIDGE_URL", "http://127.0.0.1:18923")
    model = os.environ.get("TELEGLANCE_BRIDGE_MODEL", "deepseek-v4.1-flash-free")
    timeout = float(os.environ.get("TELEGLANCE_BRIDGE_TIMEOUT", "60"))

    for item in digest.get("queue", []):
        item.setdefault("gist_source", "rules")
        if item.get("level") != "needs_reply":
            continue
        full = ""
        if texts:
            full = texts.get((item.get("chat_id"), item.get("message_id")), "")
        source_text = full or item.get("gist", "")
        gist = None
        last_exc: Exception | None = None
        for _attempt in range(2):  # one retry on transient bridge errors
            try:
                gist = llm_gist(source_text, item.get("sender", "unknown"),
                                bridge_url=bridge_url, model=model,
                                timeout=timeout)
                break
            except Exception as exc:  # bridge down / timeout / bad reply
                last_exc = exc
        if gist is None:
            _log(f"fallback to rule gist for {item.get('sender')!r}: {last_exc}")
            continue
        item["gist_rules"] = item["gist"]
        item["gist"] = gist
        item["gist_source"] = "llm"
        _log(f"{item.get('sender')}: {gist!r} (llm)")
    return digest
