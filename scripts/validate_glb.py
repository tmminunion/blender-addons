#!/usr/bin/env python3
"""Validasi GLB pion/karakter 3D Ludo.

  python3 scripts/validate_glb.py samples/*.glb
  python3 scripts/validate_glb.py ~/3d-ludo/assets/pawns --json

Exit code: 0 = tanpa FAIL, 1 = ada FAIL, 2 = tidak ada file.
"""
import argparse
import glob
import json
import os
import sys

import _bootstrap
import glb_checks


def collect(paths):
    out = []
    for p in paths:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "*.glb")))
        else:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="file .glb atau folder")
    ap.add_argument("--json", action="store_true", help="keluaran JSON ringkas")
    ap.add_argument("--quiet", action="store_true", help="hanya tampilkan file yang WARN/FAIL")
    a = ap.parse_args()
    files = collect(a.paths)
    if not files:
        print("Tidak ada file .glb")
        return 2
    fails = 0
    summary = []
    for f in files:
        info, res = glb_checks.check_pawn(f)
        nf = sum(1 for l, _ in res if l == "FAIL")
        nw = sum(1 for l, _ in res if l == "WARN")
        fails += nf
        summary.append({"file": f, "fail": nf, "warn": nw, "info": info, "results": res})
        if not a.json and not (a.quiet and nf == 0 and nw == 0):
            _bootstrap.print_report(os.path.basename(f), res)
    if a.json:
        print(json.dumps(summary, indent=2, default=str))
    else:
        print("\n%d file | FAIL: %d | file dengan WARN: %d" % (
            len(files), sum(1 for s in summary if s["fail"]), sum(1 for s in summary if s["warn"])))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
