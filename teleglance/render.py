"""TeleGlance glasses output (phase 1).

Renders a digest three ways:

* ``glasses_payload.txt`` — Screen 1 (the triage queue) as the plain text
  a text container would carry, capped at the Even Hub documented
  1,000-char page-create limit.
* ``glasses_page.json`` — the same screen expressed in the documented
  Even Hub container model (``textObject`` / ``listObject`` with the SDK's
  property names), ready for the phase-2 TypeScript plugin to send via
  ``createStartUpPageContainer``. Phase 1 does not run the SDK; this file
  is the contract between the Python pipeline and the plugin.
* ``preview.html`` — a local page that mimics the 576x288 monochrome-green
  G2 display (Screen 1 queue + Screen 2 detail for the top item) so the
  owner can see exactly what a glance looks like without hardware.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

PAGE_CHAR_LIMIT = 1000  # documented: createStartUpPageContainer text cap
QUEUE_LINES = 6         # top bar + up to 6 items + footer fits ~8 lines


def header_line(counts: dict) -> str:
    return f"TELEGLANCE · {counts['needs_you']} need you · {counts['handled']} handled"


def build_payload(digest: dict) -> str:
    counts = digest["counts"]
    lines = [header_line(counts)]
    for item in digest["queue"][:QUEUE_LINES]:
        lines.append(item["glance"])
    if not digest["queue"]:
        lines.append("All clear. Nothing needs you.")
    lines.append("tap: open · swipe: scroll · 2×tap: exit")
    payload = "\n".join(lines)
    assert len(payload) <= PAGE_CHAR_LIMIT, (
        f"payload {len(payload)} chars exceeds the documented "
        f"{PAGE_CHAR_LIMIT}-char page-create limit"
    )
    return payload


def build_page(digest: dict) -> dict:
    """Screen 1 in the documented Even Hub container model."""
    counts = digest["counts"]
    queue = digest["queue"][:QUEUE_LINES]
    return {
        "containerTotalNum": 3,
        "textObject": [
            {
                "xPosition": 0, "yPosition": 0, "width": 576, "height": 36,
                "borderWidth": 0, "borderColor": 5, "paddingLength": 4,
                "containerID": 1, "containerName": "topbar",
                "content": header_line(counts), "isEventCapture": 0,
            },
            {
                "xPosition": 0, "yPosition": 252, "width": 576, "height": 36,
                "borderWidth": 0, "borderColor": 5, "paddingLength": 4,
                "containerID": 3, "containerName": "footer",
                "content": "tap: open · swipe: scroll · 2×tap: exit",
                "isEventCapture": 0,
            },
        ],
        "listObject": [
            {
                "xPosition": 0, "yPosition": 40, "width": 576, "height": 208,
                "borderWidth": 0, "borderColor": 5, "paddingLength": 4,
                "containerID": 2, "containerName": "queue", "isEventCapture": 1,
                "itemContainer": {
                    "itemCount": len(queue),
                    "itemName": [i["glance"] for i in queue],
                },
            }
        ],
    }


def build_preview(digest: dict) -> str:
    counts = digest["counts"]
    queue = digest["queue"][:QUEUE_LINES]
    rows = "\n".join(
        f'<div class="row{" hot" if i["level"] == "needs_reply" else ""}">'
        f'{html.escape(i["glance"])}</div>'
        for i in queue
    ) or '<div class="row">All clear. Nothing needs you.</div>'

    top = digest["queue"][0] if digest["queue"] else None
    if top:
        when = top["date"][11:16] if len(top["date"]) >= 16 else top["date"]
        detail = f"""<div class="bar">{html.escape(top['sender'])} · {html.escape(top['chat_title'])} · {when}</div>
<div class="gist">{html.escape(top['gist'])}</div>
<div class="why">why this ranked: {html.escape(', '.join(top['reasons']))}</div>
<div class="actions">SEND · VOICE EDIT · SKIP · SNOOZE</div>
<div class="note">Draft replies and tap actions arrive with the phase-2 plugin + LLM step.</div>"""
    else:
        detail = '<div class="gist">All clear. Nothing needs you.</div>'

    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<title>TeleGlance — G2 preview (576×288)</title>
<style>
  body {{ background:#111; color:#9d9; font-family:ui-monospace, Menlo, Consolas, monospace;
         display:flex; flex-direction:column; align-items:center; gap:28px; padding:28px; }}
  h1 {{ font-size:15px; font-weight:normal; color:#cfe8cf; }}
  .label {{ color:#7a7; font-size:12px; margin-bottom:6px; }}
  .screen {{ width:576px; height:288px; background:#000; color:#4dff4d;
            border:1px solid #2a5d2a; padding:10px 12px; box-sizing:border-box;
            font-size:19px; line-height:1.45; overflow:hidden; white-space:pre-wrap; }}
  .bar {{ border-bottom:1px solid #2a5d2a; padding-bottom:4px; margin-bottom:6px; }}
  .row {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
  .row.hot {{ color:#b6ffb6; }}
  .foot {{ border-top:1px solid #2a5d2a; margin-top:6px; padding-top:4px; color:#39c939; }}
  .gist {{ margin:8px 0; }}
  .why {{ color:#39c939; font-size:15px; margin:8px 0; }}
  .actions {{ border-top:1px solid #2a5d2a; margin-top:10px; padding-top:6px; }}
  .note {{ color:#2f8f2f; font-size:13px; margin-top:8px; }}
</style>
</head>
<body>
<h1>TeleGlance — Even G2 preview · static render of output/digest.json · not the real device</h1>
<div>
  <div class="label">SCREEN 1 — TRIAGE QUEUE</div>
  <div class="screen"><div class="bar">{html.escape(header_line(counts))}</div>
{rows}
<div class="foot">tap: open · swipe: scroll · 2×tap: exit</div></div>
</div>
<div>
  <div class="label">SCREEN 2 — TOP ITEM DETAIL</div>
  <div class="screen">{detail}</div>
</div>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TeleGlance glasses renderer")
    ap.add_argument("--digest", default="output/digest.json")
    ap.add_argument("--outdir", default="output")
    args = ap.parse_args(argv)

    digest_path = Path(args.digest)
    if not digest_path.exists():
        print(f"error: digest not found: {digest_path} — run the digest step first.",
              file=sys.stderr)
        return 2
    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    payload = build_payload(digest)
    (outdir / "glasses_payload.txt").write_text(payload + "\n", encoding="utf-8")
    (outdir / "glasses_page.json").write_text(
        json.dumps(build_page(digest), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    (outdir / "preview.html").write_text(build_preview(digest), encoding="utf-8")
    print(f"render: glasses_payload.txt ({len(payload)} chars, limit {PAGE_CHAR_LIMIT}) · "
          f"glasses_page.json · preview.html -> {outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
