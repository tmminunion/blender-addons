#!/usr/bin/env bash
# Zip addon untuk dipasang di Blender: Edit > Preferences > Add-ons > Install from Disk
set -euo pipefail
cd "$(dirname "$0")/.."
VER=$(grep -oP '"version":\s*\(\K[0-9, ]+' ludo3d_dlc_tools/__init__.py 2>/dev/null | tr -d ' ' | tr ',' '.' || true)
VER=${VER:-0.0.0}
OUT="exports/ludo3d_dlc_tools_v${VER}.zip"
mkdir -p exports
rm -f "$OUT"
python3 -m compileall -q ludo3d_dlc_tools >/dev/null
zip -qr "$OUT" ludo3d_dlc_tools -x '*/__pycache__/*' '*.pyc'
echo "OK: $OUT ($(du -h "$OUT" | cut -f1))"
