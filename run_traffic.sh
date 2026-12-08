#!/usr/bin/env bash
# Start the live traffic bridge and expose it over wss via Tailscale Funnel.
#   BACKEND=fake ./run_traffic.sh   -> test without SUMO
set -euo pipefail
cd "$(dirname "$0")"
export TRAFFIC_TOKEN="${TRAFFIC_TOKEN:-$(cat .traffic_token 2>/dev/null || (python3 -c 'import secrets;print(secrets.token_urlsafe(9))' | tee .traffic_token))}"
echo "Token: $TRAFFIC_TOKEN"
tailscale funnel --bg 8765 >/dev/null && tailscale funnel status
echo "On the Quest, open the site once with ?bridge=wss://<your-funnel-host>&token=$TRAFFIC_TOKEN (it is remembered afterwards)."
trap 'tailscale funnel --https=443 off >/dev/null 2>&1 || true' EXIT
.venv-traffic/bin/python traffic/bridge.py --backend "${BACKEND:-sumo}" --token "$TRAFFIC_TOKEN"
