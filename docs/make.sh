#!/bin/bash
# Builds the user manual with fresh pictures.   bash docs/make.sh SITE_FOLDER OUT.pdf
# It uses its own temporary data folder with sample data, on port 8096. The real data folder is never read.
set -u; D="$(cd "$(dirname "$0")" && pwd)"; SITE="$(cd "$1" && pwd)"; case "$2" in /*|?:*) OUT="$2";; *) OUT="$PWD/$2";; esac
W="$(mktemp -d)"; export YA_DATA="$(cygpath -m "$W/data")" YA_BASE=http://127.0.0.1:8096 YA_PORT=8096 PYTHONIOENCODING=utf8; w() { cygpath -m "$1"; }
curl -s -o /dev/null http://127.0.0.1:8096/healthz && { echo "Port 8096 is in use. Close that program first."; exit 1; }
cd "$SITE"; python tests/serve.py >"$W/server.log" 2>&1 & P=$!; trap 'kill $P 2>/dev/null' EXIT; for i in $(seq 40); do curl -sf -o /dev/null http://127.0.0.1:8096/healthz && break; sleep .25; done
N="node --experimental-websocket --no-warnings"; cp "$D/manual.html" "$W/"; cp -r "$SITE/public/fonts" "$W/fonts" 2>/dev/null; sed -i 's#url(/fonts/#url(#g' "$W/fonts/fonts.css" 2>/dev/null
$N "$(w "$D/shots.mjs")" "$(w "$SITE")" "$(w "$W/shots")" || { echo "The pictures are not complete. The PDF was not changed."; exit 1; }
$N "$(w "$D/pdf.mjs")" "$(w "$SITE")" "$(w "$W/manual.html")" "$(w "$OUT")"; R=$?; echo "Pictures: $(w "$W/shots")"; exit $R
