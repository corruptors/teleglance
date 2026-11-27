#!/usr/bin/env bash
# TeleGlance phase-1 demo: fixtures -> store -> digest -> glasses output.
# Runs fully offline on the Python standard library.
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p data output

echo "== 1/3 collect (fixture mode) =="
python3 -m teleglance.collector --mode fixture \
  --fixture fixtures/sample_chats.jsonl --out data/messages.jsonl

echo "== 2/3 prioritise =="
python3 -m teleglance.digest --in data/messages.jsonl --out output/digest.json

echo "== 3/3 render for the glasses =="
python3 -m teleglance.render --digest output/digest.json --outdir output

echo
echo "--- glasses payload (Screen 1) ---"
cat output/glasses_payload.txt
echo "----------------------------------"
echo "Outputs: output/digest.json · output/glasses_payload.txt · output/glasses_page.json · output/preview.html"
echo "Open output/preview.html in a browser to see the 576x288 G2 preview."
