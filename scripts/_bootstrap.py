"""Tambahkan utils/ ke sys.path agar bisa diimpor tanpa memuat addon (yang butuh bpy)."""
import os
import sys

UTILS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ludo3d_dlc_tools", "utils")
sys.path.insert(0, os.path.normpath(UTILS))

ICON = {"OK": "[ OK ]", "WARN": "[WARN]", "FAIL": "[FAIL]", "INFO": "[INFO]"}


def print_report(title, results):
    """Cetak hasil; kembalikan jumlah FAIL."""
    print("== %s" % title)
    for lvl, msg in results:
        print("  %s %s" % (ICON.get(lvl, lvl), msg))
    return sum(1 for lvl, _ in results if lvl == "FAIL")
