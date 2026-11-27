"""TeleGlance suggested-reply drafts (phase 2b, rule-based templates).

For each queue item the backend attaches a suggested reply draft so the
glasses can show Screen 3 (draft view). These drafts are **templates**,
chosen by signal regexes over the message text — no LLM, nothing is
sent, and the app labels them as template drafts on screen. An LLM
draft step can replace this later behind the same interface; the
template stays the floor/fallback, exactly like the rule gist.

Each queue item gains ``draft`` and ``draft_source``
(``"template (rule-based)"``).
"""

from __future__ import annotations

import re

MONEY_RE = re.compile(r"(\$|€|£|\bUSD\b|\bUSDT\b|\bRp\b|invoice|payment|paid|amount)", re.IGNORECASE)
CALL_RE = re.compile(r"\b(call me|give me a call|phone me|ring me)\b", re.IGNORECASE)
CODE_RE = re.compile(r"\b(PR|pull request|code review|review the|merge|commit)\b", re.IGNORECASE)
DEADLINE_MOVED_RE = re.compile(r"\b(moved|postponed|rescheduled|extended)\b.*\b(deadline|to)\b", re.IGNORECASE)
SEND_DOC_RE = re.compile(r"\b(send|share|forward)\b.*\b(invoice|document|file|report|final)\b", re.IGNORECASE)

DRAFT_SOURCE = "template (rule-based)"


def _first_name(sender: str) -> str:
    return (sender or "there").split()[0]


def make_draft(sender: str, text: str) -> str:
    """Pick a template by signal and fill it. Deterministic."""
    name = _first_name(sender)
    t = text or ""

    if CALL_RE.search(t):
        return (f"Hi {name}, of course — I'll call you tonight. "
                f"If it's urgent before then, feel free to call me first.")
    if CODE_RE.search(t):
        return (f"Hi {name}, thanks — I'll go through the PR today and "
                f"leave my comments before end of day.")
    if SEND_DOC_RE.search(t) and MONEY_RE.search(t):
        return (f"Hi {name}, thanks for the reminder — I'll send the "
                f"final invoice today, ahead of the close.")
    if DEADLINE_MOVED_RE.search(t):
        return (f"Hi {name}, thanks for the update — the new timing "
                f"works for me. I'll sign off today so nothing slips.")
    if MONEY_RE.search(t) and "?" in t:
        return (f"Hi {name}, good question — let me check the invoice "
                f"and confirm the amount and the timing today. I'll get "
                f"back to you within the hour.")
    if MONEY_RE.search(t):
        return (f"Hi {name}, thanks — I've noted the payment details "
                f"and will confirm once I've checked them today.")
    if "?" in t:
        return (f"Hi {name}, thanks for asking — let me look into it "
                f"and I'll reply properly today.")
    return (f"Hi {name}, thanks for the update — noted. I'll follow up "
            f"today if anything is needed from my side.")


def enrich_drafts(digest: dict, texts: dict) -> dict:
    """Attach a template draft to every queue item, in place.

    ``texts`` maps (chat_id, message_id) -> full message text.
    """
    for item in digest.get("queue", []):
        full = texts.get((item.get("chat_id"), item.get("message_id")), "")
        item["draft"] = make_draft(item.get("sender", ""), full or item.get("gist", ""))
        item["draft_source"] = DRAFT_SOURCE
    return digest
