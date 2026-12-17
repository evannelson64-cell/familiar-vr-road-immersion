#!/usr/bin/env bash
# Stop the background services started by launch.sh.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SUMO_DIR="/Volumes/Untitled/sumo_work"

stop_process() {
  local pid="$1"
  kill "$pid" 2>/dev/null || return 0
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 0.1
  done
  kill -9 "$pid" 2>/dev/null || true
}

stop_pidfile() {
  local name="$1" file="$2" pid
  [ -f "$file" ] || return 0
  pid="$(cat "$file" 2>/dev/null || true)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    stop_process "$pid"
    echo "stopped $name ($pid)"
  fi
  rm -f "$file"
}

stop_root() {
  local root="$1" state="$1/.run" serve_dir
  local p
  for p in wheel bridge http; do
    stop_pidfile "$p" "$state/$p.pid"
  done
  # Clean up any stragglers started outside launch.sh (matched tightly so we
  # never touch unrelated processes).
  pkill -f "$root/traffic/wheel_client.py" 2>/dev/null || true
  pkill -f "$root/traffic/sumo_bridge.py" 2>/dev/null || true
  serve_dir="$root"
  [ -d "$root/www" ] && serve_dir="$root/www"
  pkill -f "http.server 8000 --bind 127.0.0.1 --directory $serve_dir" 2>/dev/null || true
  pkill -f "$root/sumo/deps/sumo/bin/sumo -c $root/sumo/net/sumo.sumocfg" 2>/dev/null || true
}

# The desktop app runs its copy in ~/YorkvilleVR; running ./stop.sh from the
# repo should shut that down too.
stop_root "$ROOT"
RUNTIME="${YORKVILLE_RUNTIME:-$HOME/YorkvilleVR}"
if [ -d "$RUNTIME" ] && [ "$RUNTIME" != "$ROOT" ]; then
  stop_root "$RUNTIME"
fi
pkill -f "$SUMO_DIR/deps/sumo/bin/sumo -c $SUMO_DIR/net/sumo.sumocfg" 2>/dev/null || true

if [ -x /usr/local/bin/tailscale ]; then
  /usr/local/bin/tailscale funnel --https=443 off >/dev/null 2>&1 || true
elif [ -x /Applications/Tailscale.app/Contents/MacOS/tailscale ]; then
  /Applications/Tailscale.app/Contents/MacOS/tailscale funnel --https=443 off >/dev/null 2>&1 || true
fi
echo "Yorkville background services stopped."
