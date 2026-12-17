#!/usr/bin/env bash
# Sync the simulator to a non-TCC-protected runtime (~/YorkvilleVR) and build
# "Yorkville Drive.app" on the Desktop and in ~/Applications.
#
# macOS LaunchServices blocks AppleScript applets from running scripts inside
# Documents, so the desktop icon runs the copy in ~/YorkvilleVR instead.
# Re-run this script after changing index.html, traffic scripts, assets, or the
# launcher; the bridge token is kept identical so the Quest bookmark survives.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME="${YORKVILLE_RUNTIME:-$HOME/YorkvilleVR}"
WWW="$RUNTIME/www"
ICON="$ROOT/assets/mac-icon/YorkvilleDrive.icns"

echo "Syncing runtime to $RUNTIME"
mkdir -p "$RUNTIME" "$RUNTIME/.run" "$WWW" "$RUNTIME/traffic"

# --- browser files (served from $RUNTIME/www) --------------------------------
rsync -a --delete "$ROOT/assets/" "$WWW/assets/"
cp "$ROOT"/*.html "$WWW/"
cp "$ROOT"/*.json "$WWW/"
cp "$ROOT/yorkville_sample.glb" "$WWW/"

# --- traffic + wheel scripts --------------------------------------------------
rsync -a --delete --exclude '__pycache__' "$ROOT/traffic/" "$RUNTIME/traffic/"

# --- launcher scripts ---------------------------------------------------------
install -m 755 "$ROOT/launch.sh" "$RUNTIME/launch.sh"
install -m 755 "$ROOT/stop.sh" "$RUNTIME/stop.sh"

# --- persistent bridge token (shared with repo so the Quest link stays valid) -
if [ -s "$ROOT/.traffic_token" ]; then
  cp "$ROOT/.traffic_token" "$RUNTIME/.traffic_token"
elif [ -s "$RUNTIME/.traffic_token" ]; then
  cp "$RUNTIME/.traffic_token" "$ROOT/.traffic_token"
else
  python3 -c 'import secrets; print(secrets.token_urlsafe(12))' >"$ROOT/.traffic_token"
  cp "$ROOT/.traffic_token" "$RUNTIME/.traffic_token"
fi
chmod 600 "$ROOT/.traffic_token" "$RUNTIME/.traffic_token"

# --- Python environment for bridge + wheel reader ----------------------------
if [ -d "$ROOT/.venv-traffic" ]; then
  mkdir -p "$RUNTIME/.venv-traffic"
  rsync -a --delete "$ROOT/.venv-traffic/" "$RUNTIME/.venv-traffic/"
else
  echo "warning: $ROOT/.venv-traffic missing; runtime bridge/wheel cannot start" >&2
fi

# --- self-contained SUMO build + Yorkville net (no external drive at runtime) -
SUMO_SRC="${SUMO_SRC:-/Volumes/Untitled/sumo_work}"
if [ -x "$SUMO_SRC/deps/sumo/bin/sumo" ] && [ -d "$SUMO_SRC/src/sumo-1.29.0/tools/traci" ]; then
  echo "Syncing SUMO runtime (this can take a few seconds)"
  mkdir -p "$RUNTIME/sumo/deps/sumo/bin" "$RUNTIME/sumo/deps/sumo/lib" \
    "$RUNTIME/sumo/deps/sumo/share" "$RUNTIME/sumo/tools/traci" \
    "$RUNTIME/sumo/tools/sumolib" "$RUNTIME/sumo/net/out"
  rsync -a --delete "$SUMO_SRC/deps/sumo/bin/" "$RUNTIME/sumo/deps/sumo/bin/"
  rsync -a --delete "$SUMO_SRC/deps/sumo/lib/" "$RUNTIME/sumo/deps/sumo/lib/"
  rsync -a --delete "$SUMO_SRC/deps/sumo/share/" "$RUNTIME/sumo/deps/sumo/share/"
  rsync -a --delete --exclude '__pycache__' \
    "$SUMO_SRC/src/sumo-1.29.0/tools/traci/" "$RUNTIME/sumo/tools/traci/"
  rsync -a --delete --exclude '__pycache__' \
    "$SUMO_SRC/src/sumo-1.29.0/tools/sumolib/" "$RUNTIME/sumo/tools/sumolib/"
  rsync -a --delete "$SUMO_SRC/net/out/" "$RUNTIME/sumo/net/out/"
  cp "$SUMO_SRC/net/sumo.sumocfg" "$RUNTIME/sumo/net/sumo.sumocfg"
elif [ -x "$RUNTIME/sumo/deps/sumo/bin/sumo" ]; then
  echo "note: $SUMO_SRC not mounted; keeping existing self-contained SUMO copy"
else
  echo "warning: SUMO source not found at $SUMO_SRC; runtime will need the external drive" >&2
fi

# --- macOS app wrappers -------------------------------------------------------
build_app() {
  local app="$1"
  local launch_log="$RUNTIME/.run/launch-app.log"
  rm -rf "$app"
  osacompile -o "$app" -e "on run
  do shell script \"/bin/bash '$RUNTIME/launch.sh' >> '$launch_log' 2>&1 || true\"
end run"
  if [ -f "$ICON" ]; then
    cp "$ICON" "$app/Contents/Resources/YorkvilleDrive.icns"
    /usr/libexec/PlistBuddy -c "Set :CFBundleIconFile YorkvilleDrive" "$app/Contents/Info.plist" >/dev/null 2>&1 \
      || /usr/libexec/PlistBuddy -c "Add :CFBundleIconFile string YorkvilleDrive" "$app/Contents/Info.plist" >/dev/null
  fi
  touch "$app"
  echo "Installed $app"
}

mkdir -p "$HOME/Desktop" "$HOME/Applications"
build_app "$HOME/Desktop/Yorkville Drive.app"
build_app "$HOME/Applications/Yorkville Drive.app"

echo "Done. Double-click Yorkville Drive on the Desktop."
echo "Stop services with: $RUNTIME/stop.sh   (or ./stop.sh in the repo)"
