# TeleGlance

**Your Telegram, handled at a glance.**

TeleGlance is an AI chief-of-staff for the Even Realities G2 smart glasses.
It reads your Telegram chats, works out which few messages genuinely need
you, and puts only those on the glasses as a one-line gist — so your inbox
gets triaged at a glance, without taking your phone out.

> **Heads Up: Even Realities Hackathon submission** — built by Damai
> Darmawan (solo) during the build week, 23–29 November 2026.
> Tracks: Messaging & News and AI Assistants & Work; built for the
> Best Telegram Integration special prize.

## Status — phase 1 (this repository, today)

What exists and runs **now**, offline, on this machine:

- A Telegram **ingestion** step that stores messages as JSONL — from a
  Bot API collector (chats the bot is in) or from bundled fixtures.
- A transparent, **rule-based prioritisation engine** that ranks every
  message (needs a reply / FYI / noise) with its reasons attached.
- A **glasses output** step that renders the triage queue in the Even Hub
  container model, as a plain-text payload within the documented
  1,000-character page limit, and as a local 576×288 HTML preview that
  mimics the G2 display.

What exists after **phase 2a** (also today):

- The **Even Hub TypeScript plugin** (`app/`): Screen 1 (the triage
  queue as SDK containers) and Screen 2 (one item in full, with its
  scoring reasons), with tap/scroll/double-tap-exit navigation per the
  SDK event model. It builds cleanly and runs in the Even Hub
  simulator — see `app/screenshots/` and BUILD-LOG.md. The packaged
  `.ehpk` is not built yet.

What exists after **phase 2b** (also today):

- A **local backend** (`backend/`, stdlib-only Python) that runs the
  pipeline — collector → digest → LLM gist step → template draft
  step — and serves it as JSON on `GET /digest`. With
  `TELEGLANCE_BOT_TOKEN` set it also polls the Bot API; otherwise it
  runs on the fixtures.
- The **LLM gist step** (`teleglance/gist.py`): "need you" items get a
  one-line LLM gist (≤ 63 bytes, the firmware list cap) via a local
  Anthropic-style proxy; any failure falls back to the rule gist and
  is logged. Items carry `gist_source` so the origin is auditable.
- **Template drafts** (`teleglance/draft.py`): every queue item gets a
  suggested reply from the rule-based template step, labelled as such.
- The app now **fetches the digest from the backend** (the bundled
  snapshot remains the offline fallback) and has four screens:
  queue → detail → **draft** → **send step**. The send step is a
  clearly-labelled **stub**: there is no send path yet and the screen
  sends nothing. Verified end-to-end in the simulator — see the
  `p2b-*` screenshots in `app/screenshots/` and BUILD-LOG.md.

What is **not** built yet (later phases, honestly marked):

- A real send path (the send screen is a stub), and LLM-written
  drafts (drafts are templates for now; gists are the LLM step).
- MTProto ingestion of the owner's own account (see "Honest platform
  notes" below).
- The Telegram Mini App control panel and the bot digest message.
- The packaged `.ehpk` and the DoraHacks submission itself.

## Run the live-path demo (phase 2b)

Terminal 1 — the backend (pipeline → JSON on :8791):

```bash
./backend/run.sh
# optional: export TELEGLANCE_BOT_TOKEN=<token>  # also poll the Bot API
# optional: export TELEGLANCE_GIST=0             # skip the LLM gist step
```

Terminal 2 — the app, served for the simulator:

```bash
cd app && npm install && npm run build && npm run preview   # :4173
```

Terminal 3 — the Even Hub simulator:

```bash
evenhub-simulator http://127.0.0.1:4173
```

Tap through: queue → detail → draft → send stub → back → double-tap
to exit. If the backend is down, the app falls back to the bundled
snapshot and says so in its status log. On a real phone the backend
must be reachable from the phone: rebuild with
`VITE_TELEGLANCE_BACKEND=<url> npm run build` and whitelist that
origin in `app/app.json` (the local origin is whitelisted now).

## Run the offline demo (phase 1)

Requires Python 3.11+. No network, no accounts, no dependencies:

```bash
./demo.sh
```

This runs the full pipeline on the bundled sample chats
(`fixtures/sample_chats.jsonl` — 16 invented messages across DMs, groups
and channels, including duplicates and noise) and produces:

| Output | What it is |
|---|---|
| `data/messages.jsonl` | The message store |
| `output/digest.json` | Every message scored, ranked, with reasons |
| `output/glasses_payload.txt` | Screen 1 (triage queue) as container text, ≤ 1,000 chars |
| `output/glasses_page.json` | Screen 1 in the documented Even Hub container model |
| `output/preview.html` | A 576×288 monochrome-green preview of Screens 1 and 2 — open it in a browser |

## How it works

```
Telegram chats ──ingest──▶ message store (JSONL) ──score──▶ ranked digest
                                                                │
                        ┌───────────────────────────────────────┤
                        ▼                                       ▼
              glasses payload (text +               local HTML preview
              container-model JSON)                 (576×288 G2 mock)
```

**Scoring (rule-based v1).** Each message starts from a base by chat type
(DM 40 · group 15 · channel 0), then gains or loses points: VIP sender
+30, mentions you +25, reply to your message +20, a question waiting on
you +20, deadline/time signals +15, money signals +10; "no reply needed"
−45, acknowledgement-only −25, emoji-only −50, unaddressed channel
broadcast −10. Scores ≥ 60 need you (▲), 30–59 are FYI (●), the rest is
noise (○) — counted as handled, never shown. Exact duplicates within a
chat are collapsed, and your own messages are excluded. Every item in
`digest.json` lists its reasons: the ranking is auditable, not a black
box. Since phase 2b an LLM layer writes the gists for "need you" items
(with the rule gist as its fallback), and a template step drafts the
suggested replies; the rules remain the floor both must beat.

**Glance discipline.** Each queue line is capped at 120 characters (a
conservative working cap — the Even Hub documentation specifies no
per-line limit, only the 1,000-character page-create cap, which the
payload also respects and the renderer asserts).

## Live mode (optional, needs a bot token)

A bot only sees chats it belongs to, so live mode is for a bot the owner
adds to selected chats — it is **not** a way to read an existing inbox
(see below). Setup:

1. Create a bot with @BotFather and copy its token.
2. `export TELEGRAM_BOT_TOKEN=<token>` (optionally also
   `TELEGLANCE_OWNER_USERNAME` and `TELEGLANCE_OWNER_ID` for mention and
   own-message detection).
3. `pip install -r requirements.txt`
4. `python3 -m teleglance.collector --mode live --out data/messages.jsonl`
5. Run the digest and render steps as in `demo.sh`.

Never commit a token. `.env`, session files and `*.ehpk` are git-ignored.

## Honest platform notes

- **Bot API cannot read your chats.** Telegram bots only receive messages
  from chats they are in. Reading the owner's existing inbox requires an
  MTProto user session (e.g. Telethon) on the owner's own account — that
  is the full concept's ingestion route and a later phase. Phase 1 is
  deliberately limited to bot-visible chats plus fixtures, and says so.
- **The glasses render containers, not web pages.** An Even Hub app is a
  web app in the phone app's WebView; the G2 itself shows SDK text/list/
  image containers on a 576×288 monochrome-green canvas (max 4 image +
  8 other containers per page, exactly one event-capture container).
  `glasses_page.json` follows that documented model.
- **No platform speech-to-text.** The SDK provides raw microphone audio;
  voice features need an external STT service. Phase 1 has no voice.
- **No background alerts.** A glasses app cannot interrupt the user when
  it is not open; the queue is pre-computed so it is ready at a glance.

## What existed before 23 November 2026

Only the written concept (`../CONCEPT.md`, kept outside this repository).
All code in this repository was written during the hackathon build week.
The sample chats are invented fixtures, not real messages.

## Repository layout

```
teleglance/            Python package (collector, digest, render,
                       gist — LLM gist step, draft — template drafts)
fixtures/              Bundled sample chats for the offline demo
demo.sh                One-command end-to-end demo
requirements.txt       Only needed for live Bot API mode
backend/               Local backend (phase 2b): pipeline -> GET /digest
app/                   Even Hub TypeScript plugin (phases 2a–2b)
  src/                 Screens 1–4, event routing, backend fetch with
                       bundled-snapshot fallback (src/data.json)
  scripts/             prepare_data.py — rebuilds the fallback snapshot
  screenshots/         Simulator evidence (2a: queue + detail;
                       2b: p2b-* full flow incl. draft + send stub)
```

## Licence

MIT — see `LICENSE`.
