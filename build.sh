#!/usr/bin/env bash
# Rebuild the Yorkville sample from OpenStreetMap + open satellite data.
# Requires internet access. The result is deterministic for a given Ìlú version.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt

.venv/bin/ilu build \
  --bbox 41.63990,-88.43051,41.65427,-88.41128 \
  --style plain --real --max-trees 12000 \
  --json yorkville_sample.json \
  -o yorkville_sample.glb
