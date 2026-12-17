#!/usr/bin/env bash
# Start the SUMO bridge (external drive toolchain) behind a Tailscale Funnel wss:// URL.
# Needs /Volumes/Untitled mounted. See README "SUMO AI traffic".
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
[ -f .traffic_token ] || python3 -c 'import secrets;print(secrets.token_urlsafe(9))' > .traffic_token
TOKEN="$(cat .traffic_token)"
HOST="$(tailscale status --json | python3 -c 'import json,sys;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
tailscale funnel --bg 8765 >/dev/null
trap 'kill $(jobs -p) 2>/dev/null; tailscale funnel --https=443 off >/dev/null 2>&1 || true' EXIT
echo
echo "Quest link (first time only; the page remembers it):"
echo "  https://evannelson64-cell.github.io/familiar-vr-road-immersion/?bridge=wss://$HOST&token=$TOKEN"
echo
cd /Volumes/Untitled/sumo_work/net
export PYTHONPATH=/Volumes/Untitled/sumo_work/src/sumo-1.29.0/tools
# G29 steering wheel (PS3 mode): reads it and feeds the viewer. Retries until the bridge is up / wheel is plugged in.
"$ROOT/.venv-traffic/bin/python" -u "$ROOT/traffic/wheel_client.py" --token "$TOKEN" &
"$ROOT/.venv-traffic/bin/python" -u "$ROOT/traffic/sumo_bridge.py" --token "$TOKEN" --warmup 120
