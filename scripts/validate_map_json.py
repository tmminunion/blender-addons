#!/usr/bin/env python3
"""Validasi JSON peta 3D Ludo (aturan sama dengan MapLoader.validate).

  python3 scripts/validate_map_json.py samples/island.json
"""
import argparse
import os
import sys

import _bootstrap
import map_checks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    fails = 0
    for f in a.files:
        f = os.path.expanduser(f)
        try:
            txt = open(f, encoding="utf-8").read()
        except OSError as e:
            fails += _bootstrap.print_report(os.path.basename(f), [("FAIL", str(e))])
            continue
        fails += _bootstrap.print_report(os.path.basename(f), map_checks.check_map_text(txt))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
