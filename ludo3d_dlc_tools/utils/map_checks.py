"""map_checks.py — port MapLoader.validate (GDScript) ke Python, tanpa bpy.

Sumber aturan: ~/3d-ludo/scripts/MapLoader.gd (_defaults, _merge, validate).
Jika MapLoader.gd berubah, sinkronkan file ini.
"""
import copy
import json

PALETTE_KEYS = ("g1", "g2", "sand", "rock", "high", "bed", "road", "roadedge",
                "plaza", "center", "water", "outer")


def defaults():
    return {
        "version": 1,
        "order": 100,
        "menu": {"name": "Peta", "desc": "", "sky": [0.28, 0.68, 0.96], "ground": [0.30, 0.62, 0.27]},
        "arena": {"half_x": 72.0, "half_z": 51.0, "cell": 2.0},
        "water_y": -0.55,
        "bases": [[0.0, -35.0], [54.0, 0.0], [0.0, 35.0], [-54.0, 0.0]],
        "base_flat_r": 13.0,
        "base_blend_r": 23.0,
        "center": {"height": 2.4, "flat_r": 7.0, "blend_r": 20.0},
        "terrain": {"seed": 1, "amp": 0.9, "freq": 0.05, "rim": 6.5, "land_h": 0.75,
                    "flat_h": 0.6, "terrace_step": 0.0, "terrace_amt": 0.0, "clump": 0.6},
        "lakes": [],
        "hills": [],
        "roads": [[0, 1], [1, 2], [2, 3], [3, 0], [0, 2], [1, 3]],
        "palette": {},
        "environment": {
            "sky_top": [0.18, 0.42, 0.72], "sky_hor": [0.66, 0.80, 0.90],
            "sun_col": [1.0, 0.94, 0.84], "sun_energy": 0.82,
            "amb_col": [0.56, 0.68, 0.82], "amb_energy": 0.46,
            "fill_col": [0.62, 0.78, 1.0], "fog_col": [0.68, 0.80, 0.90],
            "grade_tint": [1.0, 0.98, 0.94],
        },
        "props": [],
    }


def merge(dst, src):
    out = copy.deepcopy(dst)
    for k, v in src.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def _is_list(v, n):
    return isinstance(v, list) and len(v) >= n


def validate(d):
    """Kembalikan '' jika valid, selain itu pesan error (sama dengan GDScript)."""
    bases = d["bases"]
    if not isinstance(bases, list) or len(bases) != 4:
        return "bases harus 4 titik [x, z]"
    for b in bases:
        if not _is_list(b, 2):
            return "tiap base harus [x, z]"
    ar = d["arena"]
    try:
        if float(ar["half_x"]) < 30.0 or float(ar["half_z"]) < 20.0 or float(ar["cell"]) < 0.5:
            return "ukuran arena terlalu kecil"
    except (KeyError, TypeError, ValueError):
        return "arena harus berisi half_x, half_z, cell numerik"
    for lk in d["lakes"]:
        if not _is_list(lk, 5):
            return "danau harus [cx, cz, rx, rz, kedalaman]"
    for hl in d["hills"]:
        if not _is_list(hl, 7):
            return "bukit harus [cx, cz, rx, rz, tinggi, rata, rotasi]"
    pal = d["palette"]
    for k in PALETTE_KEYS:
        if k not in pal:
            return "palet kekurangan warna: " + k
    for pr in d["roads"]:
        if not _is_list(pr, 2):
            return "jalan harus [tim_a, tim_b]"
        if not (0 <= int(pr[0]) <= 3 and 0 <= int(pr[1]) <= 3):
            return "indeks tim jalan harus 0..3"
    for pp in d["props"]:
        if not isinstance(pp, dict) or "parts" not in pp:
            return "tiap prop butuh daftar parts"
    return ""


def check_map_text(text):
    """Kembalikan list [(level, pesan)] untuk isi JSON peta."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as e:
        return [("FAIL", "JSON tidak valid: %s" % e)]
    if not isinstance(parsed, dict):
        return [("FAIL", "JSON peta bukan objek")]
    try:
        err = validate(merge(defaults(), parsed))
    except (KeyError, TypeError, ValueError) as e:
        return [("FAIL", "struktur salah: %r" % e)]
    res = []
    if err:
        res.append(("FAIL", err))
    else:
        res.append(("OK", "lolos validasi MapLoader"))
    # palet: nilai warna harus array 3/4 angka (MapLoader.color jatuh ke putih jika salah)
    for k, v in (parsed.get("palette") or {}).items():
        if not (isinstance(v, list) and len(v) in (3, 4)
                and all(isinstance(x, (int, float)) for x in v)):
            res.append(("WARN", "warna palet '%s' bukan [r,g,b(,a)] numerik" % k))
        elif any(x < 0 or x > 1 for x in v):
            res.append(("WARN", "warna palet '%s' di luar 0..1" % k))
    return res
