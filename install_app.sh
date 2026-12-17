#!/usr/bin/env bash
# Rebuild ~/Applications/Yorkville Drive.app, the no-Dock-icon launcher for launch.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$HOME/Applications/Yorkville Drive.app"
mkdir -p "$HOME/Applications" "$ROOT/.run"
rm -rf "$APP"
osacompile -o "$APP" -e "on run
  do shell script \"'$ROOT/launch.sh' >> '$ROOT/.run/launch-app.log' 2>&1 || true\"
end run"
echo "Installed $APP"
