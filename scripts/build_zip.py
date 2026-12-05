#!/usr/bin/env python3
"""Zip addon untuk Blender (Edit > Preferences > Add-ons > Install from Disk).

Default: layout Extension (Blender 4.2+): __init__.py & blender_manifest.toml di ROOT zip.
--legacy: dibungkus folder ludo3d_dlc_tools/ (add-on lama, tanpa blender_manifest.toml).

Pakai zipfile (Termux tidak punya perintah `zip`). Versi dibaca dari bl_info dan harus
sama dengan blender_manifest.toml.
"""
import argparse
import os
import re
import sys
import zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PKG = "ludo3d_dlc_tools"


def read_version():
    init = os.path.join(ROOT, PKG, "__init__.py")
    if os.path.isfile(init):
        m = re.search(r'"version"\s*:\s*\(([\d,\s]+)\)', open(init, encoding="utf-8").read())
        if m:
            return ".".join(x.strip() for x in m.group(1).split(",") if x.strip())
    return "0.0.0"


def manifest_version():
    path = os.path.join(ROOT, PKG, "blender_manifest.toml")
    if os.path.isfile(path):
        m = re.search(r'^version\s*=\s*"([^"]+)"', open(path, encoding="utf-8").read(), re.M)
        if m:
            return m.group(1)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--legacy", action="store_true", help="layout add-on lama (folder pembungkus)")
    a = ap.parse_args()
    ver = read_version()
    mv = manifest_version()
    if mv and mv != ver:
        print("ERROR: versi bl_info (%s) != blender_manifest.toml (%s)" % (ver, mv))
        return 1
    out_dir = os.path.join(ROOT, "exports")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "%s_v%s%s.zip" % (PKG, ver, "_legacy" if a.legacy else ""))
    src = os.path.join(ROOT, PKG)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for f in sorted(files):
                if f.endswith(".pyc"):
                    continue
                full = os.path.join(base, f)
                rel = os.path.relpath(full, src)
                if a.legacy:
                    if rel == "blender_manifest.toml":
                        continue
                    rel = os.path.join(PKG, rel)
                z.write(full, rel)
                n += 1
    print("OK: %s (%d file, %.1f KB, layout %s)" % (
        os.path.relpath(out, ROOT), n, os.path.getsize(out) / 1024, "legacy" if a.legacy else "extension"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
