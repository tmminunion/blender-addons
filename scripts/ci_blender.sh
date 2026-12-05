#!/usr/bin/env bash
# Build + validasi + pasang + uji addon dengan Blender asli (butuh `blender` di PATH).
# Dipakai oleh CI & release; bisa dijalankan lokal di Linux.
set -euo pipefail
cd "$(dirname "$0")/.."

TMP="${RUNNER_TEMP:-$(mktemp -d)}"
export BLENDER_USER_RESOURCES="$TMP/blender-user"   # profil terisolasi, tidak menyentuh milik pengguna
rm -rf dist "$BLENDER_USER_RESOURCES" "$TMP/ci_repo"
mkdir -p dist "$BLENDER_USER_RESOURCES" "$TMP/ci_repo"

echo "::group::Blender"
blender --version | head -1
echo "::endgroup::"

echo "::group::Build extension"
blender --command extension build --source-dir ludo3d_dlc_tools --output-dir dist
echo "::endgroup::"

shopt -s nullglob
ZIPS=(dist/*.zip)
if [ "${#ZIPS[@]}" -ne 1 ]; then echo "Harus tepat 1 zip di dist/, ada ${#ZIPS[@]}"; exit 1; fi
ZIP="${ZIPS[0]}"
echo "Zip: $ZIP"

echo "::group::Validate manifest"
blender --command extension validate "$ZIP"
echo "::endgroup::"

echo "::group::Install (repo lokal)"
blender --command extension repo-add --clear-all --name "CI Local" --directory "$TMP/ci_repo" ci_local
blender --command extension install-file -r ci_local -e "$ZIP"
echo "::endgroup::"

echo "::group::Uji di Blender"
blender --background --python-exit-code 1 --python tests/blender_ci_test.py
echo "::endgroup::"
