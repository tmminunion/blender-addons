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
import json
import struct
import tempfile

import map_checks


def make_glb(path, height=1.4, half=0.3, material="TeamPrimary", y0=0.0):
    """GLB sintetis: kotak (12 tris) dengan 1 material bernama."""
    v = [(x, y, z) for x in (-half, half) for y in (y0, y0 + height) for z in (-half, half)]
    idx = [0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3]
    pos = b"".join(struct.pack("<3f", *p) for p in v)
    ind = struct.pack("<%dH" % len(idx), *idx) + b"\x00\x00"  # pad ke kelipatan 4
    blob = pos + ind
    gltf = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [{"name": material}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
             "min": [-half, y0, -half], "max": [half, y0 + height, half]},
            {"bufferView": 1, "componentType": 5123, "count": len(idx), "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos)},
                        {"buffer": 0, "byteOffset": len(pos), "byteLength": len(ind) - 2}],
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(blob), b"BIN\x00") + blob)


with tempfile.TemporaryDirectory() as td:
    good_p = os.path.join(td, "good.glb")
    make_glb(good_p)
    info, res = glb_checks.check_pawn(good_p)
    lv = [l for l, _ in res]
    check("GLB sintetis bagus: tris=12, tinggi 1.4", info["tris"] == 12 and near(info["height"], 1.4, 1e-4))
    check("GLB sintetis bagus: tanpa FAIL/WARN", "FAIL" not in lv and "WARN" not in lv)
    off_p = os.path.join(td, "off.glb")
    make_glb(off_p, y0=0.5, material="Kulit")
    _i, res = glb_checks.check_pawn(off_p)
    msgs = " | ".join(m for _, m in res)
    check("GLB pivot salah & tanpa material tim -> WARN", "pivot bukan di kaki" in msgs and "tidak ada material" in msgs)
    junk = os.path.join(td, "junk.glb")
    open(junk, "wb").write(b"hello")
    check("GLB palsu -> FAIL", glb_checks.check_pawn(junk)[0] is None)
    e, errs = manifest.build_entry(good_p, "pawn", "good_pawn", 1, url="https://x/y.glb")
    check("manifest valid tanpa error", e is not None and not errs and len(e["sha256"]) == 64)
    e, errs = manifest.build_entry(good_p, "map", "Bad Id", 0)
    check("manifest salah dilaporkan (kind/ext, id, versi)", len(errs) >= 3)

# validator map sintetis
pal = {k: [0.5, 0.5, 0.5] for k in map_checks.PALETTE_KEYS}
good_map = {"palette": pal}
check("map minimal valid", map_checks.check_map_text(json.dumps(good_map))[0][0] == "OK")
bad = {"palette": {k: v for k, v in pal.items() if k != "water"}}
check("map tanpa warna 'water' ditolak", map_checks.check_map_text(json.dumps(bad))[0][0] == "FAIL")
check("map bases salah ditolak", map_checks.check_map_text(json.dumps(dict(good_map, bases=[[0, 0]])))[0][0] == "FAIL")
check("map JSON rusak ditolak", map_checks.check_map_text("{")[0][0] == "FAIL")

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




def test_ludo_board_and_dlc_client():
    import tempfile, zipfile
    import ludo_board, dlc_client

    assert ludo_board.rgb_to_hex((1.0, 0.5, 0.0)) == "#ff8000"
    r, g, b = ludo_board.hex_to_rgb("#ff8000")
    assert abs(r - 1.0) < 0.01 and abs(g - 0.5) < 0.01 and abs(b) < 0.01

    brd = ludo_board.default_ludo_board("pulau_tes", "Pulau Tes")
    chk = ludo_board.check_ludo_board(brd)
    assert any(l == "OK" for l, _ in chk) and not any(l == "FAIL" for l, _ in chk)

    bad = ludo_board.check_ludo_board({"id": "X", "board": {"team_colors": ["#fff"]}})
    assert any(l == "FAIL" for l, _ in bad)

    nxt, ex = dlc_client.next_version_for_id([{"id": "pulau_senja", "version": 3}], "pulau_senja")
    assert nxt == 4 and ex is not None
    nxt2, ex2 = dlc_client.next_version_for_id([{"id": "pulau_senja", "version": 3}], "baru_nih")
    assert nxt2 == 1 and ex2 is None

    body, ctype = dlc_client.encode_multipart({"id": "tes"}, "file", "tes.glb", b"glTF1234", "model/gltf-binary")
    assert b"glTF1234" in body and "multipart/form-data; boundary=" in ctype

    with tempfile.TemporaryDirectory() as td:
        sample = os.path.join(td, "tes.json")
        with open(sample, "w", encoding="utf-8") as fh:
            fh.write("{}")
        zpath = os.path.join(td, "pkg.zip")
        dlc_client.create_dlc_zip(sample, {"id": "tes", "version": 1}, zpath)
        with zipfile.ZipFile(zpath) as zf:
            names = set(zf.namelist())
            assert "tes.json" in names and "manifest.json" in names
    print("[ OK ] ludo_board & dlc_client (RGB<->Hex, validasi, next_version, multipart, zip)")

test_ludo_board_and_dlc_client()


def test_catalog_visual():
    import asset_catalog as ac

    assert ac.board_thumb_rel("sky_island") == "assets/ludo/bg_sky_island.jpg"
    assert ac.matches_query("", "x") and ac.matches_query("ninja hijau", "Ninja Ludo", "ninja_hijau", "CORE")
    assert not ac.matches_query("naga", "Ninja Ludo", "ninja_hijau", "CORE")
    assert ac.matches_query("dlc", "A", "a", "DLC")
    assert ac.paginate(47, 0, 15) == (0, 4, 0, 15)
    assert ac.paginate(47, 3, 15) == (3, 4, 45, 47)
    assert ac.paginate(47, 99, 15) == (3, 4, 45, 47)
    assert ac.paginate(0, 5, 15) == (0, 1, 0, 0)
    assert ac.thumb_filename("x", "https://a/b/av_04.png?v=1") == "thumb_x.png"
    assert ac.thumb_filename("x", "https://a/b/bg.jpg") == "thumb_x.jpg"
    assert ac.thumb_filename("x", "https://a/b/noext") == "thumb_x.png"
    assert ac._live_thumb({"thumb_url": "https://a/t.png"}) == "https://a/t.png"
    assert ac._live_thumb({"thumb": "relatif.png"}) == ""
    with tempfile.TemporaryDirectory() as td:
        assert ac.cached_thumb_path("x", "https://a/t.png", td) is None
        assert ac.prefetch_thumbs([("x", "")], td) == 0  # URL kosong dilewati
        url = "https://a/t.png"
        h = __import__("hashlib").sha1(url.encode()).hexdigest()[:8]
        fp = os.path.join(td, "%s_thumb_x.png" % h)
        with open(fp, "wb") as fh:
            fh.write(b"\x89PNG" + b"0" * 40)
        assert ac.cached_thumb_path("x", url, td) == fp
        assert ac.prefetch_thumbs([("x", url)], td) == 0  # sudah ada di cache
    print("[ OK ] katalog visual (filter, paginasi, nama & cache thumbnail)")

test_catalog_visual()

print("\n%s" % ("SEMUA LOLOS" if not fails else "GAGAL: %d" % len(fails)))
sys.exit(1 if fails else 0)
