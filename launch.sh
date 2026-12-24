#!/usr/bin/env bash
# One-click startup for the Yorkville simulator on this Mac:
#   1. local viewer server      http://localhost:8000
#   2. SUMO traffic bridge      ws://127.0.0.1:8765 (+ Tailscale Funnel for Quest)
#   3. Logitech G29 reader      feeds the bridge whenever the wheel is plugged in
#   4. opens Chrome straight into drive mode at localhost
#
# Safe to run repeatedly: already-running services are reused. Set
# YORKVILLE_NO_BROWSER=1 to skip opening Chrome.
set -u
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE="$ROOT/.run"
LOG="$STATE/launch.log"
SUMO_DIR="/Volumes/Untitled/sumo_work"
# The desktop runtime copy carries its own SUMO build/net in $ROOT/sumo so
# LaunchServices does not need to touch the external drive. Repo runs without
# that directory fall back to /Volumes/Untitled.
SUMO_LOCAL="$ROOT/sumo"
if [ -x "$SUMO_LOCAL/deps/sumo/bin/sumo" ] && [ -d "$SUMO_LOCAL/tools/traci" ] && [ -f "$SUMO_LOCAL/net/sumo.sumocfg" ]; then
  SUMO_BIN="$SUMO_LOCAL/deps/sumo/bin/sumo"
  SUMO_TOOLS="$SUMO_LOCAL/tools"
  SUMO_NET="$SUMO_LOCAL/net"
else
  SUMO_BIN="$SUMO_DIR/deps/sumo/bin/sumo"
  SUMO_TOOLS="$SUMO_DIR/src/sumo-1.29.0/tools"
  SUMO_NET="$SUMO_DIR/net"
fi
VENV="$ROOT/.venv-traffic/bin/python"
TOKEN_FILE="$ROOT/.traffic_token"
SITE="https://evannelson64-cell.github.io/familiar-vr-road-immersion/"
# The desktop app runs a copy under ~/YorkvilleVR that keeps only browser files
# in www/. Running from the repo serves its own root so nothing changes there.
SERVE_DIR="$ROOT"
[ -d "$ROOT/www" ] && SERVE_DIR="$ROOT/www"

mkdir -p "$STATE"

# Serialize launches (double-click / repeated runs) so two bridges never race.
LOCK="$STATE/launch.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  for _ in $(seq 1 60); do
    [ -d "$LOCK" ] || exit 0
    sleep 0.25
  done
  # A crashed run may have left the lock behind; ignore it only once it is old.
  if [ -d "$LOCK" ] && [ -z "$(find "$LOCK" -mmin -1 2>/dev/null)" ]; then
    rmdir "$LOCK" 2>/dev/null || true
  fi
  if ! mkdir "$LOCK" 2>/dev/null; then exit 0; fi
fi
trap 'rmdir "$LOCK" 2>/dev/null || true' EXIT

log_line() {
  printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$*" >>"$LOG"
}

notify() {
  osascript -e "display notification \"$2\" with title \"$1\"" >/dev/null 2>&1 || true
}

fail() {
  log_line "ERROR: $1"
  if [ -t 2 ]; then printf 'Yorkville Drive: %s\n' "$1" >&2; fi
  osascript -e "display dialog \"$1\" buttons {\"OK\"} default button 1 with title \"Yorkville Drive\" with icon caution" >/dev/null 2>&1 || true
  exit 1
}

port_listening() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
}

http_ready() {
  curl -fsS --max-time 1 http://127.0.0.1:8000/index.html >/dev/null 2>&1
}

stop_process() {
  local pid="$1"
  kill "$pid" 2>/dev/null || return 0
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 0.1
  done
  kill -9 "$pid" 2>/dev/null || true
}

# A long-running SUMO run can eventually drain its finite route file. Treat a
# bridge that answers but streams zero vehicles as stale instead of reusing it.
bridge_healthy() {
  [ -x "$VENV" ] || return 1
  "$VENV" - "$TOKEN" >/dev/null 2>&1 <<'PY'
import asyncio, json, sys
import websockets

async def probe():
    token = sys.argv[1]
    async with websockets.connect("ws://127.0.0.1:8765", open_timeout=2, close_timeout=1) as ws:
        if token:
            await ws.send(json.dumps({"hello": token}))
        for _ in range(80):
            msg = json.loads(await asyncio.wait_for(ws.recv(), 1.5))
            if msg.get("type") == "state":
                return bool(msg.get("vehicles"))
    return False

async def main():
    try:
        return await asyncio.wait_for(probe(), 4)
    except Exception:
        return False

sys.exit(0 if asyncio.run(main()) else 1)
PY
}

stop_bridge_service() {
  local listener pid child
  listener="$(lsof -nP -tiTCP:8765 -sTCP:LISTEN 2>/dev/null | head -1 || true)"
  if [ -n "$listener" ]; then
    for child in $(pgrep -P "$listener" 2>/dev/null || true); do
      stop_process "$child"
    done
    stop_process "$listener"
  fi
  if [ -f "$STATE/bridge.pid" ]; then
    pid="$(cat "$STATE/bridge.pid" 2>/dev/null || true)"
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && stop_process "$pid"
    rm -f "$STATE/bridge.pid"
  fi
  pkill -f "$ROOT/traffic/sumo_bridge.py" 2>/dev/null || true
  pkill -f "$ROOT/sumo/deps/sumo/bin/sumo -c $ROOT/sumo/net/sumo.sumocfg" 2>/dev/null || true
  for _ in $(seq 1 20); do
    port_listening 8765 || break
    sleep 0.1
  done
}

# --- stable bridge token (kept in .traffic_token, gitignored) ----------------
if [ ! -s "$TOKEN_FILE" ]; then
  python3 -c 'import secrets; print(secrets.token_urlsafe(12))' >"$TOKEN_FILE"
  chmod 600 "$TOKEN_FILE"
  log_line "created $TOKEN_FILE"
fi
TOKEN="$(cat "$TOKEN_FILE")"

# --- local viewer server -----------------------------------------------------
if ! http_ready; then
  if port_listening 8000; then
    fail "Port 8000 is already in use by another app. Quit it and try again."
  fi
  log_line "starting viewer server on http://localhost:8000"
  nohup python3 -m http.server 8000 --bind 127.0.0.1 --directory "$SERVE_DIR" \
    >>"$STATE/http.log" 2>&1 </dev/null &
  echo $! >"$STATE/http.pid"
  for _ in $(seq 1 30); do
    http_ready && break
    sleep 0.15
  done
  if ! http_ready; then
    fail "Local viewer server did not start. See $STATE/http.log"
  fi
fi

# --- SUMO traffic bridge -----------------------------------------------------
if port_listening 8765; then
  if bridge_healthy; then
    log_line "reusing healthy SUMO bridge (traffic active)"
  else
    log_line "existing bridge on 8765 is stale or empty; restarting it"
    stop_bridge_service
  fi
fi
if ! port_listening 8765; then
  [ -x "$VENV" ] || fail "Python environment .venv-traffic is missing."
  [ -x "$SUMO_BIN" ] || fail "SUMO not found at $SUMO_BIN. Plug in the external drive and try again."
  log_line "starting SUMO bridge on ws://127.0.0.1:8765"
  : >"$STATE/bridge.log"
  (
    cd "$SUMO_NET" || exit 1
    PYTHONPATH="$SUMO_TOOLS" nohup "$VENV" -u "$ROOT/traffic/sumo_bridge.py" \
      --sumo "$SUMO_BIN" --config "$SUMO_NET/sumo.sumocfg" \
      --traffic-speed-scale 2.4 \
      --token "$TOKEN" --warmup 120 >>"$STATE/bridge.log" 2>&1 </dev/null &
    echo $! >"$STATE/bridge.pid"
  )
  for _ in $(seq 1 100); do
    port_listening 8765 && break
    sleep 0.2
  done
  if ! port_listening 8765; then
    fail "SUMO bridge did not start. See $STATE/bridge.log"
  fi
  # The bridge finishes its warm-up before it answers the first state message.
  for _ in $(seq 1 150); do
    grep -q "warm-up done" "$STATE/bridge.log" 2>/dev/null && break
    sleep 0.2
  done
  if ! bridge_healthy; then
    fail "SUMO bridge started but is not streaming vehicles. See $STATE/bridge.log"
  fi
fi

# --- Logitech G29 reader ------------------------------------------------------
wheel_running() {
  [ -f "$STATE/wheel.pid" ] || return 1
  local pid
  pid="$(cat "$STATE/wheel.pid" 2>/dev/null || true)"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}
if ! wheel_running; then
  existing="$(pgrep -f "$ROOT/traffic/wheel_client.py" 2>/dev/null | head -1 || true)"
  if [ -n "$existing" ]; then
    printf '%s\n' "$existing" >"$STATE/wheel.pid"
  elif [ -x "$VENV" ]; then
    log_line "starting Logitech G29 reader"
    nohup "$VENV" -u "$ROOT/traffic/wheel_client.py" --token "$TOKEN" \
      >>"$STATE/wheel.log" 2>&1 </dev/null &
    echo $! >"$STATE/wheel.pid"
  fi
fi

# --- public tunnel for the Quest (stable Tailscale Funnel on :8765) ---------
TAILSCALE=""
if [ -x /usr/local/bin/tailscale ]; then
  TAILSCALE=/usr/local/bin/tailscale
elif [ -x /Applications/Tailscale.app/Contents/MacOS/tailscale ]; then
  TAILSCALE=/Applications/Tailscale.app/Contents/MacOS/tailscale
fi
TUNNEL_HOST=""
if [ -n "$TAILSCALE" ]; then
  "$TAILSCALE" funnel --bg 8765 >/dev/null 2>&1 || log_line "tailscale funnel enable failed"
  TUNNEL_HOST="$("$TAILSCALE" status --json 2>/dev/null | python3 -c '
import json, sys
try:
    print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))
except Exception:
    pass
' 2>/dev/null || true)"
fi
if [ -n "$TUNNEL_HOST" ]; then
  QUEST_URL="${SITE}?bridge=wss://${TUNNEL_HOST}&token=${TOKEN}"
  printf '%s\n' "$QUEST_URL" >"$STATE/quest-link.txt"
else
  QUEST_URL=""
  log_line "Tailscale Funnel unavailable; Quest traffic will be offline"
fi

# --- open the simulator in a dedicated Chrome window ------------------------
LOCAL_URL="http://localhost:8000/index.html?mode=drive&token=${TOKEN}"
if [ "${YORKVILLE_NO_BROWSER:-0}" != "1" ]; then
  CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  if [ -x "$CHROME" ]; then
    nohup "$CHROME" --app="$LOCAL_URL" >>"$STATE/chrome.log" 2>&1 </dev/null &
    disown 2>/dev/null || true
  else
    open "$LOCAL_URL" >/dev/null 2>&1 || true
  fi
fi

log_line "ready (desktop: $LOCAL_URL | quest: ${QUEST_URL:-unavailable})"
if [ -t 1 ]; then
  echo "Yorkville simulator ready"
  echo "  Desktop: http://localhost:8000/index.html?mode=drive"
  [ -n "$QUEST_URL" ] && echo "  Quest:   $QUEST_URL"
fi
if [ "${YORKVILLE_NO_BROWSER:-0}" != "1" ]; then
  notify "Yorkville Drive" "SUMO traffic and G29 wheel are running."
fi
exit 0
