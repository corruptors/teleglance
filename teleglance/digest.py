"""TeleGlance prioritisation engine (phase 1, rule-based v1).

Turns the message store (JSONL) into a ranked digest of glance items for
the G2. No LLM in phase 1: scoring is transparent rules, and every item
carries its reasons so the owner (and the judges) can see *why* it ranked.

Rules (additive, starting from a per-chat-type base):

* base: DM +40 · group +15 · channel +0
* VIP sender +30
* mentions the owner +25
* reply to one of the owner's messages +20
* question, in a DM or addressed to the owner +20 (elsewhere +5)
* deadline / time signal ("today", "14:00", "deadline", ...) +15
* money signal ($, invoice, payment, ...) +10
* sender says no reply is needed -45
* acknowledgement-only text ("thanks!", "ok") -25
* emoji / near-empty text -50
* channel broadcast with no mention -10

Levels: score >= 60 -> needs_reply (▲) · 30-59 -> fyi (●) · < 30 -> noise (○).
Noise stays out of the glasses queue but is counted as handled.

Each glance line is capped at GLANCE_MAX chars (120 — a conservative
working cap chosen for phase 1; the Even Hub docs specify no per-line
limit, only a 1,000-char page-create cap — see ../TECH-NOTES.md).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

GLANCE_MAX = 120
GIST_MAX = 96

DEFAULT_VIP = {"Maya Chen", "Mom"}

DEADLINE_RE = re.compile(
    r"\b(today|tonight|tomorrow|deadline|due|asap|urgent|eod|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    r"|\b\d{1,2}:\d{2}\b",
    re.IGNORECASE,
)
MONEY_RE = re.compile(
    r"(\$|€|£|\bUSD\b|\bUSDT\b|\bRp\b|invoice|payment|paid|price|amount)",
    re.IGNORECASE,
)
NO_REPLY_RE = re.compile(r"no (need to|reply needed|need) .*repl|no reply needed", re.IGNORECASE)
ACK_RE = re.compile(r"^(ok|okay|thanks|thank you|got it|noted|👍|🙏)[!. ]*$", re.IGNORECASE)


def _is_emoji_only(text: str) -> bool:
    stripped = re.sub(r"[\s\W]", "", text, flags=re.UNICODE)
    return len(text.strip()) <= 6 and stripped == ""


def make_gist(text: str) -> str:
    """One-line gist: whitespace-collapsed first sentence, length-capped."""
    flat = re.sub(r"\s+", " ", text).strip()
    first = re.split(r"(?<=[.?!])\s+", flat, maxsplit=1)[0]
    gist = first if len(first) >= 12 else flat
    if len(gist) > GIST_MAX:
        gist = gist[: GIST_MAX - 1].rstrip() + "…"
    return gist


def make_glance(marker: str, sender: str, gist: str) -> str:
    line = f"{marker} {sender} — {gist}"
    if len(line) > GLANCE_MAX:
        line = line[: GLANCE_MAX - 1].rstrip() + "…"
    return line


def score_message(rec: dict, vip: set[str]) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    chat_type = rec.get("chat_type", "group")
    base = {"dm": 40, "group": 15, "channel": 0}.get(chat_type, 0)
    score += base
    reasons.append(f"{chat_type} base +{base}")

    text = rec.get("text", "")
    if rec.get("sender") in vip:
        score += 30
        reasons.append("VIP sender +30")
    addressed = bool(rec.get("mentions_owner") or rec.get("reply_to_owner"))
    if rec.get("mentions_owner"):
        score += 25
        reasons.append("mentions you +25")
    if rec.get("reply_to_owner"):
        score += 20
        reasons.append("reply to your message +20")
    if "?" in text:
        if chat_type == "dm" or addressed:
            score += 20
            reasons.append("question awaiting reply +20")
        else:
            score += 5
            reasons.append("question +5")
    if DEADLINE_RE.search(text):
        score += 15
        reasons.append("deadline/time signal +15")
    if MONEY_RE.search(text):
        score += 10
        reasons.append("money signal +10")
    if NO_REPLY_RE.search(text):
        score -= 45
        reasons.append("sender said no reply needed -45")
    if ACK_RE.match(text.strip()):
        score -= 25
        reasons.append("acknowledgement only -25")
    if _is_emoji_only(text):
        score -= 50
        reasons.append("emoji/near-empty -50")
    if chat_type == "channel" and not addressed:
        score -= 10
        reasons.append("channel broadcast -10")
    return score, reasons


def level_for(score: int) -> tuple[str, str]:
    if score >= 60:
        return "needs_reply", "▲"
    if score >= 30:
        return "fyi", "●"
    return "noise", "○"


def build_digest(records: list[dict], vip: set[str] | None = None) -> dict:
    vip = DEFAULT_VIP if vip is None else vip

    # Dedupe: same chat + same normalised text -> keep the earliest copy.
    seen: dict[tuple, dict] = {}
    deduped = 0
    for rec in sorted(records, key=lambda r: r.get("date", "")):
        norm = re.sub(r"[^a-z0-9]+", " ", rec.get("text", "").lower()).strip()
        key = (rec.get("chat_id"), norm)
        if key in seen:
            deduped += 1
            continue
        seen[key] = rec
    unique = list(seen.values())

    items = []
    own = 0
    for rec in unique:
        if rec.get("is_owner"):
            own += 1
            continue
        score, reasons = score_message(rec, vip)
        level, marker = level_for(score)
        gist = make_gist(rec.get("text", ""))
        items.append({
            "level": level,
            "marker": marker,
            "sender": rec.get("sender", "unknown"),
            "chat_title": rec.get("chat_title", ""),
            "chat_id": rec.get("chat_id"),
            "message_id": rec.get("message_id"),
            "date": rec.get("date", ""),
            "score": score,
            "reasons": reasons,
            "gist": gist,
            "glance": make_glance(marker, rec.get("sender", "unknown"), gist),
        })

    order = {"needs_reply": 0, "fyi": 1, "noise": 2}
    items.sort(key=lambda i: (order[i["level"]], -i["score"], i["date"]))
    for idx, item in enumerate(items, start=1):
        item["rank"] = idx

    needs = [i for i in items if i["level"] == "needs_reply"]
    fyi = [i for i in items if i["level"] == "fyi"]
    noise = [i for i in items if i["level"] == "noise"]
    return {
        "counts": {
            "read": len(records),
            "duplicates_collapsed": deduped,
            "own_messages_excluded": own,
            "needs_you": len(needs),
            "fyi": len(fyi),
            "noise": len(noise),
            "handled": len(items) - len(needs),
        },
        "queue": needs + fyi,
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TeleGlance digest engine")
    ap.add_argument("--in", dest="in_path", default="data/messages.jsonl")
    ap.add_argument("--out", dest="out_path", default="output/digest.json")
    ap.add_argument("--vip", default="",
                    help="comma-separated VIP sender names (overrides defaults)")
    args = ap.parse_args(argv)

    in_path = Path(args.in_path)
    if not in_path.exists():
        print(f"error: message store not found: {in_path} — run the collector first.",
              file=sys.stderr)
        return 2
    records = [json.loads(line) for line in
               in_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    vip = {v.strip() for v in args.vip.split(",") if v.strip()} or None
    digest = build_digest(records, vip=vip)

    out_path = Path(args.out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    c = digest["counts"]
    print(f"digest: {c['read']} read · {c['needs_you']} need you · "
          f"{c['fyi']} fyi · {c['noise']} noise · "
          f"{c['duplicates_collapsed']} duplicates collapsed -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
