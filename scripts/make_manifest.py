#!/usr/bin/env python3
"""Buat entry manifest DLC (sha256, id bersih, cek ekstensi vs kind).

  python3 scripts/make_manifest.py exports/pawns/juara_cyber.glb --kind pawn --id juara_cyber \
      --version 1 --title "Juara Cyber" --url https://.../juara_cyber.glb

Tanpa --out, hasil dicetak ke stdout. Dengan --out entry ditambahkan/diganti
(berdasarkan id+kind) di file JSON {"packages": [...]}.
"""
import argparse
import json
import os
import sys

import _bootstrap
import manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--kind", required=True)
    ap.add_argument("--id", required=True, dest="pkg_id")
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--title")
    ap.add_argument("--url", default="")
    ap.add_argument("--thumb-url", default="")
    ap.add_argument("--out", help="file manifest JSON untuk ditambah/diperbarui")
    a = ap.parse_args()

    entry, errs = manifest.build_entry(os.path.expanduser(a.file), a.kind, a.pkg_id,
                                       a.version, a.title, a.url, a.thumb_url)
    for e in errs:
        print("[ERR ] " + e, file=sys.stderr)
    if entry is None or errs:
        return 1
    if not a.url:
        print("[WARN] --url kosong; DlcManager mengabaikan paket tanpa url http", file=sys.stderr)
    if not a.out:
        print(json.dumps(entry, indent=2, ensure_ascii=False))
        return 0
    data = {"packages": []}
    if os.path.isfile(a.out):
        with open(a.out, encoding="utf-8") as f:
            data = json.load(f)
    pk = [p for p in data.get("packages", []) if not (p.get("id") == entry["id"] and p.get("kind") == entry["kind"])]
    pk.append(entry)
    data["packages"] = pk
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("OK: %s (%s) v%d -> %s" % (entry["id"], entry["kind"], entry["version"], a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
