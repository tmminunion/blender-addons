#!/usr/bin/env python3
"""Uji logika murni (tanpa bpy): pawn_math, check_info, naming, manifest, validator vs sampel."""
import os
import sys

import _bootstrap  # noqa: F401  (menambah utils/ ke sys.path)
import glb_checks
import manifest
import naming
import pawn_math

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
fails = []


def check(name, cond):
    print(("[ OK ] " if cond else "[FAIL] ") + name)
    if not cond:
        fails.append(name)


def near(a, b, e=1e-6):
    return abs(a - b) < e


# pawn_math
s, c = pawn_math.compute_normalize((-1, -2, 3), (3, 2, 7), 1.4)
check("compute_normalize skala = 1.4/4", near(s, 0.35))
check("compute_normalize center (1,0,3)", c == (1.0, 0.0, 3.0))
try:
    pawn_math.compute_normalize((0, 0, 1), (1, 1, 1), 1.4)
    check("tinggi nol ditolak", False)
except ValueError:
    check("tinggi nol ditolak", True)
check("blender_bbox_to_gltf", pawn_math.blender_bbox_to_gltf((0, -1, 0), (2, 3, 4)) == ((0, 0, -3), (2, 4, 1)))
check("decimate_ratio 1.0 bila di bawah target", pawn_math.decimate_ratio(3000, 3900) == 1.0)
r = pawn_math.decimate_ratio(8000, 4000)
check("decimate_ratio < 0.5 (margin)", 0.4 < r < 0.5)

# check_info dengan data dari "scene"
good = {"tris": 3000, "bbox_min": [-0.3, 0.0, -0.3], "bbox_max": [0.3, 1.4, 0.3], "height": 1.4,
        "materials": ["TeamPrimary", "Skin"], "file_size": None}
lv = [l for l, _ in glb_checks.check_info(good)]
check("check_info pion bagus tanpa FAIL/WARN", "FAIL" not in lv and "WARN" not in lv)
bad = dict(good, tris=30000, bbox_min=[-0.3, 0.5, -0.3], materials=["Skin"])
lv = [l for l, _ in glb_checks.check_info(bad)]
check("check_info pion buruk: FAIL(tris) + WARN(pivot/material)", "FAIL" in lv and lv.count("WARN") >= 2)

# naming & manifest
check("sanitize_id", naming.sanitize_id(" Juara Cyber!! ") == "juara_cyber")
check("is_valid_id", naming.is_valid_id("a_1") and not naming.is_valid_id("A b"))
glb = os.path.join(ROOT, "samples", "ninja_hijau.glb")
if os.path.isfile(glb):
    e, errs = manifest.build_entry(glb, "pawn", "ninja_hijau", 1, url="https://x/y.glb")
    check("manifest valid tanpa error", e is not None and not errs and len(e["sha256"]) == 64)
    info, res = glb_checks.check_pawn(glb)
    check("sampel GLB tanpa FAIL", all(l != "FAIL" for l, _ in res))

# Urutan matriks yang dipakai operator (Rz @ S @ T(-c)) harus menghasilkan dasar z=0 & terpusat
try:
    import math
    import numpy as np
    bmin, bmax = (2.0, -1.0, 5.0), (4.0, 3.0, 8.0)
    sc, cc = pawn_math.compute_normalize(bmin, bmax, 1.4)
    T = np.eye(4); T[:3, 3] = [-cc[0], -cc[1], -cc[2]]
    S = np.diag([sc, sc, sc, 1.0])
    a = math.radians(90)
    R = np.array([[math.cos(a), -math.sin(a), 0, 0], [math.sin(a), math.cos(a), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    pts = np.array([[x, y, z, 1.0] for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])])
    out = (R @ S @ T @ pts.T).T[:, :3]
    check("matriks normalisasi: dasar z=0", abs(out[:, 2].min()) < 1e-9)
    check("matriks normalisasi: tinggi 1.4", abs(out[:, 2].max() - 1.4) < 1e-9)
    check("matriks normalisasi: terpusat x,y", abs(out[:, 0].mean()) < 1e-9 and abs(out[:, 1].mean()) < 1e-9)
except ImportError:
    print("[INFO] numpy tidak ada, uji matriks dilewati")

print("\n%s" % ("SEMUA LOLOS" if not fails else "GAGAL: %d" % len(fails)))
sys.exit(1 if fails else 0)
