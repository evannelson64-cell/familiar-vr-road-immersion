#!/usr/bin/env bash
# Serve the browser viewer. HOST=0.0.0.0 ./serve.sh to allow other devices on the LAN.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"

echo "Open http://localhost:$PORT/"
python3 -m http.server "$PORT" --bind "$HOST"
