"""Telegram ingestion for TeleGlance (phase 1).

Two sources, one store:

* ``fixture`` mode — copies the bundled sample chats into the store so the
  whole pipeline demos offline. Standard library only.
* ``live`` mode — polls the Telegram Bot API (``getUpdates``) with a bot
  token read from an environment variable, normalises each update into the
  store schema and appends new messages. Requires ``requests``.

Honest scope note: a Telegram *bot* only ever sees messages from chats the
bot is a member of (plus DMs sent to the bot). It cannot read the owner's
existing chats — that is a hard Bot API platform fact. The full TeleGlance
concept ingests the owner's own account via MTProto (Telethon); that is a
later phase. This collector covers bot-visible chats and fixtures.

Store schema (one JSON object per line, JSONL):

    message_id, chat_id, chat_title, chat_type (dm|group|channel),
    sender, sender_id, username, date (ISO 8601), text,
    mentions_owner, reply_to_owner, is_owner
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

API_BASE = "https://api.telegram.org/bot{token}/{method}"


# --------------------------------------------------------------------------
# Store helpers
# --------------------------------------------------------------------------

def record_key(rec: dict) -> tuple:
    return (rec.get("chat_id"), rec.get("message_id"))


def load_store(path: Path) -> list[dict]:
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            records.append(json.loads(line))
    return records


def append_records(path: Path, records: list[dict]) -> tuple[int, int]:
    """Append records, skipping (chat_id, message_id) duplicates.

    Returns (added, skipped).
    """
    seen = {record_key(r) for r in load_store(path)}
    added, skipped = 0, 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for rec in records:
            key = record_key(rec)
            if key in seen:
                skipped += 1
                continue
            seen.add(key)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            added += 1
    return added, skipped


# --------------------------------------------------------------------------
# Fixture mode
# --------------------------------------------------------------------------

def collect_fixture(fixture_path: Path, out_path: Path) -> tuple[int, int]:
    records = load_store(fixture_path)
    return append_records(out_path, records)


# --------------------------------------------------------------------------
# Live Bot API mode
# --------------------------------------------------------------------------

def _chat_type(raw: str) -> str:
    return {"private": "dm", "group": "group", "supergroup": "group",
            "channel": "channel"}.get(raw, "group")


def normalize_message(msg: dict, owner_id: int | None) -> dict | None:
    """Convert one Bot API Message object into the store schema."""
    if not isinstance(msg, dict) or "message_id" not in msg:
        return None
    chat = msg.get("chat", {})
    sender = msg.get("from", {}) or {}
    text = msg.get("text") or msg.get("caption") or ""
    if not text:
        # Media-only message: keep a placeholder so it can be classified FYI.
        text = "[media message]"
    entities = msg.get("entities", []) or []
    mentions_owner = False
    owner_username = os.environ.get("TELEGLANCE_OWNER_USERNAME", "").lstrip("@")
    if owner_username:
        mentions_owner = f"@{owner_username}" in text
    for ent in entities:
        if ent.get("type") == "mention" and owner_username:
            frag = text[ent.get("offset", 0): ent.get("offset", 0) + ent.get("length", 0)]
            if frag.lstrip("@").lower() == owner_username.lower():
                mentions_owner = True
    reply = msg.get("reply_to_message") or {}
    reply_to_owner = bool(
        owner_id is not None and (reply.get("from", {}) or {}).get("id") == owner_id
    )
    from datetime import datetime, timezone
    date = datetime.fromtimestamp(msg.get("date", 0), tz=timezone.utc).isoformat()
    return {
        "message_id": msg["message_id"],
        "chat_id": chat.get("id"),
        "chat_title": chat.get("title") or chat.get("first_name") or "chat",
        "chat_type": _chat_type(chat.get("type", "private")),
        "sender": " ".join(
            p for p in [sender.get("first_name", ""), sender.get("last_name", "")] if p
        ) or sender.get("username", "unknown"),
        "sender_id": sender.get("id"),
        "username": sender.get("username", ""),
        "date": date,
        "text": text,
        "mentions_owner": mentions_owner,
        "reply_to_owner": reply_to_owner,
        "is_owner": bool(owner_id is not None and sender.get("id") == owner_id),
    }


def collect_live(token: str, out_path: Path, timeout: int = 0) -> tuple[int, int]:
    """One getUpdates pass. Returns (added, skipped)."""
    import requests  # lazy: fixture mode must run on the stdlib alone

    resp = requests.get(
        API_BASE.format(token=token, method="getUpdates"),
        params={"timeout": timeout, "allowed_updates": ["message", "channel_post"]},
        timeout=timeout + 15,
    )
    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Bot API error: {payload.get('description', 'unknown')}")

    me = requests.get(API_BASE.format(token=token, method="getMe"), timeout=15).json()
    # The bot's own id is not the owner's; owner detection in live mode uses
    # TELEGLANCE_OWNER_ID when set (the owner's numeric Telegram user id).
    owner_id_env = os.environ.get("TELEGLANCE_OWNER_ID", "")
    owner_id = int(owner_id_env) if owner_id_env.isdigit() else None
    _ = me  # getMe is a connectivity check in phase 1; result not stored

    records = []
    for update in payload.get("result", []):
        msg = update.get("message") or update.get("channel_post")
        rec = normalize_message(msg, owner_id) if msg else None
        if rec:
            records.append(rec)
    return append_records(out_path, records)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TeleGlance Telegram collector")
    ap.add_argument("--mode", choices=["fixture", "live"], default="fixture")
    ap.add_argument("--fixture", default="fixtures/sample_chats.jsonl")
    ap.add_argument("--out", default="data/messages.jsonl")
    ap.add_argument("--token-env", default="TELEGRAM_BOT_TOKEN",
                    help="env var holding the bot token (live mode)")
    ap.add_argument("--timeout", type=int, default=0,
                    help="long-poll seconds for getUpdates (live mode)")
    args = ap.parse_args(argv)

    out_path = Path(args.out)
    if args.mode == "fixture":
        added, skipped = collect_fixture(Path(args.fixture), out_path)
        source = f"fixture {args.fixture}"
    else:
        token = os.environ.get(args.token_env, "")
        if not token:
            print(f"error: env var {args.token_env} is not set — "
                  "create a bot with @BotFather and export the token first.",
                  file=sys.stderr)
            return 2
        added, skipped = collect_live(token, out_path, timeout=args.timeout)
        source = "Bot API getUpdates"
    print(f"collector: {source} -> {out_path}: {added} new, {skipped} duplicates skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
