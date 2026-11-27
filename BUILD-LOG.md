# TeleGlance — Build Log

## Phase 1 — 2026-11-23 (Mon, build day 1)

Owner said GAS at 17:59 WIB. Phase 1 scope: verify the portal, research
the platform, scaffold, and get the core pipeline working locally.
**Nothing was submitted, no accounts were created, no money was spent,
no repository was published.** This repo is local-only.

### Portal verification (detail: ../PORTAL.md)

- The brief's competehub URL 404s; the live slug is
  `competehub.dev/en/competitions/dorahackseven-realities`. The
  authoritative portal is DoraHacks:
  https://dorahacks.io/hackathon/even-realities/detail
- **Submissions are open** (build week started Nov 23, 12:00 Dubai).
- **Deadline confirmed, matching the concept note exactly:**
  Nov 29, 23:59 Dubai = Nov 29, 19:59 UTC = **Nov 30, 02:59 WIB**.
- Deliverables: public repo + README with setup · demo video ≤ 3 min
  (simulator or G2) · short description · **feature requests (up to 5 —
  required, was missing from the concept's package list)** · optional
  `.ehpk`.
- ⚠ Three discrepancies vs CONCEPT.md, flagged in PORTAL.md:
  (1) official track names are *Messaging & News* / *Crypto & DeFi* /
  *Exchanges & Stocks* / *AI Assistants & Work* — there is no "AI &
  Agent Apps" or "Telegram Mini Apps" track; up to 2 tracks may be
  entered; (2) track 2nd place pays **$375**, not $500 (the $375 figure
  is the one that sums the pool to exactly $10,000); (3) official
  judging weights are 25/20/20/15/20, not the concept's 30/25/20/15/10.
- Not verified: the owner's own DoraHacks registration/team state
  (needs a logged-in check; owner-gated, phase 2).

### Platform research (detail: ../TECH-NOTES.md)

- App = Vite/TypeScript web app in the phone app's WebView; the G2
  renders SDK containers only (576×288, monochrome green, ≤ 4 image +
  8 other containers per page, exactly one event-capture container).
- Text caps: 1,000 chars on page create/rebuild, 2,000 on upgrade.
  No documented per-line limit → our glance cap of 120 chars is a
  chosen conservative cap, recorded as such.
- **ASR question answered:** the platform provides raw mic audio only;
  there is no built-in STT/LLM/TTS. Voice edit (phase 2+) needs an
  external STT service; the typed-edit fallback is the safe default.
- Exit contract confirmed: double-tap on root →
  `bridge.shutDownPageContainer(1)`.
- Packaging: `evenhub init` (app.json) → `evenhub pack` → `.ehpk`
  (~10 MB cap). Store review does not gate the DoraHacks submission.

### Built today

```
teleglance/
├── LICENSE (MIT) · README.md · .gitignore · requirements.txt
├── demo.sh                     one-command offline demo
├── fixtures/sample_chats.jsonl 16 invented messages (DMs/groups/channels)
└── teleglance/
    ├── collector.py   fixture loader + Bot API getUpdates collector
    ├── digest.py      rule-based scoring (auditable reasons per item)
    └── render.py      glasses payload + container-model JSON + HTML preview
```

- Collector: token only from env (`TELEGRAM_BOT_TOKEN`); dedupe by
  (chat_id, message_id); fixture path is stdlib-only, `requests` is
  imported lazily for live mode only.
- Digest: chat-type base + VIP/mention/reply/question/deadline/money
  boosts; no-reply/ack/emoji/channel-broadcast penalties; exact-duplicate
  collapse per chat; owner's own messages excluded; levels ▲/●/○ at
  60/30. Glance lines capped at 120 chars in code.
- Render: Screen-1 payload asserted ≤ 1,000 chars (documented cap);
  `glasses_page.json` mirrors the documented container model (top bar
  text, queue list as the single event-capture container, footer text);
  `preview.html` mocks both screens at 576×288 in monochrome green.

### Verified (real run, this machine)

`./demo.sh` executed end-to-end, twice:

- Run 1: 16 stored → digest: **16 read · 5 need you · 2 fyi · 6 noise ·
  2 duplicates collapsed · 1 own message excluded · 8 handled**.
- Queue order is sane: Maya's invoice question (score 115, reasons
  listed) → Mom's call request → Rudi's @-mention PR request → Brian's
  deadline/payment update → Dewi's invoice deadline; FYI: Brian's
  contract note, the Solana mint window.
- Payload: **524 chars** (limit 1,000). **0 of 13 glance lines exceed
  120 chars.** `glasses_page.json`: 3 containers, queue itemCount 6,
  exactly one event-capture container.
- Run 2 (idempotency): collector added 0, skipped 16; identical digest.

### Honest gaps — phase 2 and later (all owner-gated where noted)

1. **Real bot token** — owner creates a bot via @BotFather and provides
   the token via env at runtime (never committed). Needed only for live
   mode; the concept's real ingestion is MTProto (Telethon) on the
   owner's own account, because the Bot API cannot read existing chats —
   that session setup is owner-gated too.
2. **Even Hub developer account** (hub.evenrealities.com) — not created;
   needed for the SDK/simulator/CLI install and any `.ehpk` upload.
3. **TypeScript plugin + simulator** — Screens 1/2/4 with real
   tap/swipe handling; `glasses_page.json` is the contract it consumes.
4. **LLM step** — gist/draft generation with display-budget prompts;
   the rule engine stays as the auditable floor/fallback.
5. **Send path, Mini App, bot digest** — per the concept's must-ship
   list; the demo video (≤ 3 min) and the DoraHacks BUIDL (incl. the
   up-to-5 API feature requests and the corrected track selection:
   Messaging & News + AI Assistants & Work) are the final phase.
6. **Safe submit target: 29 Nov 2026 (WIB)** — hard deadline
   Nov 30, 02:59 WIB.

## 2026-11-23 ~18:33 WIB — Even tooling installed on the VM (main session)
- SDK/CLI/simulator are npm packages, no Even Hub account needed to install or develop locally: `npm install -g @evenrealities/evenhub-cli @evenrealities/evenhub-simulator` (landed in ~/.npm-global). evenhub CLI verified: v0.2.0.
- Simulator binary initially failed on missing libwebkit2gtk-4.1.so.0; installed libwebkit2gtk-4.1-0 via apt (root, Xvfb present). Verified: `xvfb-run -a evenhub-simulator` now launches and prints usage — it takes a targetUrl (the app URL to load), which arrives with the phase-2 TypeScript plugin.
- The Even Hub account gates only the web console / .ehpk upload, not local development or simulation.

## Phase 2a — 2026-11-23 (Mon, build day 1, evening)

Scope: the Even Hub TypeScript plugin — Screens 1–2 wired to the
phase-1 digest, built locally and run in the Even Hub simulator with
screenshot evidence. **No package was uploaded, no BUIDL submitted,
no money spent.** The Even Hub account was not used (local only).

### Scaffold (app/)

- `evenhub init` (CLI **0.2.0**, non-interactive with `--json`) generated
  `app/app.json`; edited to package_id `com.damaidarmawan.teleglance`,
  name TeleGlance, version 0.1.0, min_sdk_version 0.0.16,
  min_app_version 2.2.10, entrypoint index.html. `permissions` is an
  empty array for now: the app makes **no** network calls in 2a (data
  is bundled). The network permission + backend-origin whitelist must
  be added when live wiring lands, and pack-time validation of the
  manifest is still untested (no `evenhub pack` run in 2a).
- Vite **8.3.8** + TypeScript **7.0.2** (node 22.23.4), SDK
  `@evenrealities/even_hub_sdk` pinned to exactly **0.0.16** (the
  current latest; matches min_sdk_version). All API signatures were
  taken from the installed SDK's own `dist/index.d.ts`, per the
  TECH-NOTES advice — the shipped JS bundle is obfuscated.
- `app/scripts/prepare_data.py` builds `app/src/data.json` from the
  phase-1 outputs: digest queue + counts, with each item's full message
  text joined from the phase-1 store on (chat_id, message_id). The file
  is committed so the app builds standalone; it is a **static snapshot**
  and is labelled as such in the data file, the code and the UI log.

### The two screens (app/src/pages.ts, app/src/main.ts)

- **Screen 1 — queue.** `createStartUpPageContainer` exactly once:
  top bar text (`TELEGLANCE · 5 need you · 8 handled`), the queue as a
  list container (the single event-capture container), footer hint
  text. Same geometry as the phase-1 container model. Every page is
  checked with the SDK's own `validateEvenHubPageContainer` before it
  is sent.
- **Screen 2 — detail.** `rebuildPageContainer`: sender top bar, one
  event-capture text container with the item's full text + its scoring
  reasons + chat/date (guarded to the documented 1,000-char rebuild
  cap; the text container scrolls on overflow), footer hint.
- **Navigation.** Queue tap → detail; detail tap → back to queue;
  double-tap → `bridge.shutDownPageContainer(1)` (the documented exit
  contract). Scroll is firmware-native. A plain-browser fallback renders
  the same queue into the DOM when no Even host answers within 10 s.

### Two platform facts the docs did not tell us (simulator-measured)

1. **List item names cap at 63 BYTES (UTF-8).** The first simulator run
   rejected the startup page: "list item text length 85 exceeds limit
   of 63 bytes". The phase-1 120-char glance line is therefore too long
   for list items (it stays valid for text payloads). Fix in
   `pages.ts`: a dedicated `listLine()` truncates marker + sender +
   gist to ≤ 63 bytes on a code-point boundary. This also means the
   phase-1 `glasses_page.json` model would fail on firmware as-is —
   superseded by the app.
2. **The simulator host's event shapes differ from the PB model.**
   Measured with the simulator's own Up/Down/Click/Double Click
   buttons, driven headlessly (xdotool over Xvfb):
   - A list click arrives as a `listEvent` with **no eventType**;
     `currentSelectItemIndex` is present once the selection has been
     scrolled, absent before (selection starts at 0). Scroll itself
     sends no event.
   - A double-click arrives as a `sysEvent` with eventType 3
     (DOUBLE_CLICK_EVENT) — the exit path fired and the simulator
     display went black, i.e. the app really exited.
   - A tap on the detail page (text capture container) arrives as a
     **typeless sysEvent**, not a textEvent; scrolling the detail text
     is silent.
   Routing in `main.ts` honours typed events exactly and treats the
   typeless shapes above as the taps they measurably are, each scoped
   to the screen where it was observed. The real phone host fills
   eventType per the PB model; the typed paths are the primary ones.

### Verified (real runs, this machine)

- `npm run build` (tsc --noEmit + vite build) is clean; output in
  `app/dist/` (index.html + one JS bundle, ~85 KB).
- Simulator (evenhub-simulator under Xvfb, app served by vite preview
  on :4173): startup page returned **success (0)**; the queue rendered
  in monochrome green with the selection border on item 1.
- Full navigation loop driven headlessly and screenshot-verified:
  scroll ×2 → click opened item #2 (Rudi Hartono, score 75, reasons
  listed) → click returned to the queue
  (`rebuildPageContainer(queue) -> true`); a no-scroll click opened
  item #0 (Maya Chen, score 115, full text + all five reasons);
  detail text scrolls; double-click exited the app.
- Screenshots (full simulator window + glasses-only crops) in
  `app/screenshots/`: `screen1-queue.png`,
  `screen1-queue-glasses.png`, `screen2-detail-rudi.png`,
  `screen2-detail-rudi-glasses.png`, `screen1-queue-after-back.png`.
- Environment note: the VM restarted mid-session and rolled back the
  apt-installed simulator dependency; `libwebkit2gtk-4.1-0` and
  `xdotool` were reinstalled via apt and the run was redone. Worth
  knowing for the demo-video phase: the simulator needs that library
  plus Xvfb on this box.

### Honest gaps — phase 2b and later

1. **Live wiring.** The app reads a static snapshot. Next: collector →
   small backend → app fetch (plus the app.json network whitelist),
   or a dev-time data drop. The bot token exists (owner-provided via
   BotFather, phase 2) but no live run has happened yet.
2. **LLM gist/draft step** — not started; Screen 2 shows the raw
   message text and the rule reasons. Draft replies and any send path
   are unbuilt (the concept's Screen 3/4 territory).
3. **Packaging.** `evenhub pack` not run; manifest validation at pack
   time, the ~10 MB cap and the portal upload are all still open, and
   the upload itself is owner-gated.
4. **Real-host event check.** The typed-event paths are written from
   the SDK's PB-aligned types but only the simulator's shapes are
   measured. A QR sideload to a real G2 would settle it; no device is
   available.
5. **Demo video** (≤ 3 min) — not started. The simulator flow above is
   the obvious script for it.
6. **Safe submit target stands: 29 Nov 2026 (WIB)** — hard deadline
   Nov 30, 02:59 WIB.

## Phase 2b — 2026-11-23 (Mon, build day 1, late evening)

Scope: the non-gated remainder of phase 2 — local backend + live-path
wiring, the LLM gist step, and Screens 3–4. **No `evenhub pack` run,
nothing uploaded, no BUIDL submitted, no money spent.**

### Backend (backend/server.py, stdlib-only Python)

- `ThreadingHTTPServer` on `127.0.0.1:8791`
  (`TELEGLANCE_BACKEND_HOST`/`_PORT` override). Endpoints:
  `GET /health`, `GET /digest`. CORS `*` (the WebView fetches
  cross-origin; a deployed backend should pin the origin — noted in
  the code). The payload is cached and rebuilt when older than
  `TELEGLANCE_REFRESH_SECONDS` (60) or on `?refresh=1`. The server
  listens immediately and warms the cache in a background thread —
  the first build runs the LLM gist step and took ~7 minutes under
  this machine's shared-bridge load; early `/digest` calls block on
  the same build rather than failing.
- Pipeline per build: fixture records via the phase-1 collector
  loader → **if `TELEGLANCE_BOT_TOKEN` is set**, one Bot API
  `getUpdates` pass via `collector.collect_live` (the same
  normalisation the collector CLI and the tgbot helper pattern use)
  into `backend/data/bot_store.jsonl` (git-ignored via the `data/`
  rule), merged and deduped → `digest.build_digest` → gist step →
  draft step → full text joined onto each queue item. The token is
  read from the environment only, never written to disk or logged.
- Run it with `./backend/run.sh`. The live poll is implemented but was
  **not exercised in this phase** — no token is present in this
  environment (it lives in the owner's connector store, not in env),
  so verification below ran on fixtures, same as phases 1–2a.

### App fetch wiring + app.json whitelist

- New `app/src/data.ts`: `loadDigest()` fetches `BACKEND_DIGEST_URL`
  (default `http://127.0.0.1:8791/digest`, overridable at build time
  via `VITE_TELEGLANCE_BACKEND`) with a 20 s timeout, validates the
  payload shape, and on any failure falls back to the bundled
  `src/data.json` snapshot, logging which origin won. `pages.ts`
  builders now take the digest as an argument; the static import is
  only the fallback (`bundledDigest`). `prepare_data.py` stays as the
  fallback-snapshot builder (docstring updated).
- `app.json`: `permissions` was `[]` in 2a; it now carries the network
  permission in the CLI's own schema (read from the installed CLI's
  validator): `[{name: "network", desc: "…", whitelist:
  ["http://127.0.0.1:8791"]}]`. Version bumped to 0.2.0. The whitelist
  holds the local dev origin; a phone-reachable backend origin must
  replace it at deployment build time (also documented in
  `app/src/config.ts`).
- Build is clean (`tsc --noEmit && vite build`, bundle ~87 KB).

### LLM gist step (teleglance/gist.py)

- Route: `POST {TELEGLANCE_BRIDGE_URL}/v1/messages`, default bridge
  `http://127.0.0.1:18923` — the local seek bridge, an Anthropic-style
  proxy. Auth is the launcher's dummy bearer (`seek-bridge-dummy`,
  exactly as `cc-test-launch.py` configures Claude Code); the bridge
  holds the real upstream credential, and no real key exists in this
  repo. Model default `deepseek-v4.1-flash-free` (the bridge's current
  upstream; `TELEGLANCE_BRIDGE_MODEL` overrides). System prompt demands
  a single line ≤ 45 chars; the result is cleaned and hard-capped at
  **63 UTF-8 bytes** on a code-point boundary (the phase-2a list cap).
- Applies to `needs_reply` items only; FYI items keep the rule gist.
  Each item records `gist_source` (`llm`/`rules`); the rule gist is
  preserved on `gist_rules` when the LLM wins. One retry per item on
  transient errors. **Any failure falls back to the rule gist and is
  logged** — the pipeline never blocks on the LLM. `TELEGLANCE_GIST=0`
  disables the step.
- Measured on the fixture set (bridge heavily shared on this box):
  3 of 5 gists came from the LLM, 2 fell back:
  - Mom — LLM: "Call Mom tonight to catch up, nothing urgent"
  - Rudi Hartono — LLM: "Damaidams: review PR today, deploy blocked"
  - Dewi Lestari — LLM: "Final invoice due by 17:00 for finance close"
  - Maya Chen — fallback (bridge returned a textless response on both
    attempts): rule gist kept
  - Brian Osei — fallback (same cause): rule gist kept
  The fallbacks are the designed behaviour, and the backend log shows
  each one with its reason.

### Draft step + Screens 3–4

- `teleglance/draft.py`: a suggested reply per queue item from
  rule-based templates keyed on message signals (call request, PR
  review, invoice question, deadline move, send-document, generic
  question, generic update). Items carry `draft` +
  `draft_source: "template (rule-based)"`. This is deliberately **not**
  an LLM step in 2b; the interface leaves room for one.
- Navigation chain (2a contracts kept — tap forward, double-tap →
  `shutDownPageContainer(1)`; the measured typeless-event routing from
  2a is unchanged and now also serves Screens 3–4):
  queue tap → **Screen 2 detail** (now with a `Gist (LLM|rules):`
  header line) → tap → **Screen 3 draft**: "SUGGESTED REPLY — template
  draft / Generated by the rule-based template step; it has NOT been
  sent anywhere." + the draft → tap → **Screen 4 send stub**: top bar
  "Send · stub", body opens "SEND — STUB. Nothing will be sent." and
  explains there is no send path and tapping only returns to the
  queue → tap → back to Screen 1. **Screen 4 sends nothing — there is
  no send code path in the app or backend.**

### Verified (real run, this machine)

- Backend standalone: `/health` ok; `/digest` returns the full payload
  (counts 16 read · 5 need you · 2 fyi · 6 noise · 8 handled; gists
  and drafts as above).
- Simulator end-to-end (Xvfb + `vite preview` :4173 + backend :8791,
  driven headlessly with the simulator's own buttons): the app's
  status log shows `digest fetched from backend:
  http://127.0.0.1:8791/digest` and `createStartUpPageContainer ->
  success (0)`; the queue renders the LLM gists in the list lines;
  Click → detail #0 (Maya, `rebuildPageContainer(detail #0) -> true`);
  Click → draft (`draft #0 -> true`); Click → send stub
  (`sendstub #0 -> true`); Click → queue (`queue -> true`);
  Double Click → `sysEvent type=3` → `shutDownPageContainer(1)` and
  the glasses display went black (app exited).
- Screenshots in `app/screenshots/` (full window + glasses crops,
  all verified non-blank with the expected content):
  `p2b-screen1-queue-live.png`, `p2b-screen1-queue-glasses.png`,
  `p2b-screen2-detail.png`, `p2b-screen3-draft.png`,
  `p2b-screen3-draft-glasses.png`, `p2b-screen4-sendstub.png`,
  `p2b-screen4-sendstub-glasses.png`,
  `p2b-screen1-queue-after-back.png`.
- Environment: `libwebkit2gtk-4.1-0` survived this session (no
  reinstall needed); Xvfb from the earlier session was reused.

### Honest gaps — remaining, all owner-gated where noted

1. **Live bot poll not exercised** (see Backend above): code-complete,
   needs `TELEGLANCE_BOT_TOKEN` in the environment to run.
2. **Drafts are templates, not LLM.** The gist step is the only LLM
   step; an LLM draft step can slot behind the same fields.
3. **No send path.** Screen 4 is a stub by design; sending needs the
   bot send route plus an owner-confirmed UX contract.
4. **Packaging (owner-gated).** `evenhub pack` still not run; pack-time
   manifest validation of the new network permission/whitelist is
   untested, as is the portal upload.
5. **Demo video** (≤ 3 min) — not started; the verified simulator flow
   above is the script for it.
6. **BUIDL submission (owner-gated)** — not submitted. Safe target
   stands: **29 Nov 2026 (WIB)**, hard deadline Nov 30, 02:59 WIB.
7. **Real-host checks** unchanged from 2a: typed-event paths and the
   phone-reachable backend URL are unverified on a real G2/phone —
   no device available.
