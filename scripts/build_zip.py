#!/usr/bin/env python3
"""Zip addon untuk Blender (Edit > Preferences > Add-ons > Install from Disk).

Pakai zipfile (Termux tidak punya perintah `zip`). Versi dibaca dari bl_info di __init__.py.
"""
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


def main():
    out_dir = os.path.join(ROOT, "exports")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "%s_v%s.zip" % (PKG, read_version()))
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(os.path.join(ROOT, PKG)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if f.endswith(".pyc"):
                    continue
                full = os.path.join(base, f)
                z.write(full, os.path.relpath(full, ROOT))
                n += 1
    print("OK: %s (%d file, %.1f KB)" % (os.path.relpath(out, ROOT), n, os.path.getsize(out) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
