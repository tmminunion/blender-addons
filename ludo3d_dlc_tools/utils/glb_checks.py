"""glb_checks.py — validasi GLB pion/karakter sesuai standar 3D Ludo.

Murni stdlib (tanpa bpy/trimesh) supaya jalan di Termux maupun di dalam Blender.
Standar (dari tools/postprocess_glb.py di ~/3d-ludo):
  pivot di dasar kaki, tinggi ~1.8, hadap +Z, < 4000 tris, < 300 KB,
  material slot TeamPrimary / TeamAccent / TeamGlow.
"""
import json
import math
import os
import struct

TARGET_HEIGHT = 1.8
HEIGHT_TOL_WARN = 0.15
PIVOT_Y_TOL = 0.05
PIVOT_XZ_TOL = 0.15
TRIS_WARN = 4000
TRIS_FAIL = 20000
SIZE_WARN = 300 * 1024
SIZE_FAIL = 5 * 1024 * 1024
TEAM_MATERIALS = ("TeamPrimary", "TeamAccent", "TeamGlow")

# Perilaku runtime game (PawnCatalog.gd): pion DLC diskalakan otomatis.
FIT_TARGET_H = 1.40
FIT_MAX_FOOTPRINT = 0.95
FIT_MIN, FIT_MAX = 0.5, 1.3
# Nama material (lowercase) yang diwarnai tim oleh apply_team_color_to_pawn
TINT_PRIMARY = {"teamprimary", "team_primary"}
TINT_ACCENT = {"teamaccent", "team_accent", "deepred", "deep_red", "rosemask", "rose_mask",
               "emerald", "lavaorange", "lava_orange"}
TINT_GLOW = {"teamglow", "team_glow", "neoncyan", "neon_cyan", "neonmagenta", "neon_magenta"}
TINT_SOFT = {"iceblue", "ice_blue", "crystal"}
TINT_ALL = TINT_PRIMARY | TINT_ACCENT | TINT_GLOW | TINT_SOFT

OK, WARN, FAIL, INFO = "OK", "WARN", "FAIL", "INFO"


def read_glb(path):
    """Kembalikan (gltf_json:dict). Raise ValueError jika bukan GLB valid."""
    with open(path, "rb") as f:
        head = f.read(12)
        if len(head) < 12:
            raise ValueError("file terlalu pendek")
        magic, version, length = struct.unpack("<4sII", head)
        if magic != b"glTF":
            raise ValueError("bukan file GLB (magic salah)")
        if version != 2:
            raise ValueError("versi glTF %d tidak didukung (harus 2)" % version)
        chunk_head = f.read(8)
        if len(chunk_head) < 8:
            raise ValueError("chunk JSON hilang")
        clen, ctype = struct.unpack("<I4s", chunk_head)
        if ctype != b"JSON":
            raise ValueError("chunk pertama bukan JSON")
        return json.loads(f.read(clen).decode("utf-8"))


# ---------------------------------------------------------------- matriks 4x4 (column-major)
def _identity():
    return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def _mul(a, b):
    out = [0.0] * 16
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4))
    return out


def _trs(t, q, s):
    x, y, z, w = q
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    r = [
        1 - 2 * (yy + zz), 2 * (xy + wz), 2 * (xz - wy), 0,
        2 * (xy - wz), 1 - 2 * (xx + zz), 2 * (yz + wx), 0,
        2 * (xz + wy), 2 * (yz - wx), 1 - 2 * (xx + yy), 0,
        0, 0, 0, 1,
    ]
    for c in range(3):
        for k in range(3):
            r[c * 4 + k] *= s[c]
    r[12], r[13], r[14] = t
    return r


def _node_matrix(node):
    if "matrix" in node:
        return list(node["matrix"])
    return _trs(node.get("translation", (0, 0, 0)),
                node.get("rotation", (0, 0, 0, 1)),
                node.get("scale", (1, 1, 1)))


def _xform(m, p):
    return (
        m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
        m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
        m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14],
    )


def _walk(gltf):
    """Hasilkan (node_index, world_matrix) untuk node bermesh di scene aktif."""
    nodes = gltf.get("nodes", [])
    scenes = gltf.get("scenes", [])
    roots = scenes[gltf.get("scene", 0)].get("nodes", []) if scenes else list(range(len(nodes)))
    stack = [(i, _identity()) for i in roots]
    seen = 0
    while stack and seen < 100000:
        seen += 1
        idx, parent = stack.pop()
        node = nodes[idx]
        world = _mul(parent, _node_matrix(node))
        if "mesh" in node:
            yield idx, world
        for c in node.get("children", []):
            stack.append((c, world))


def analyze(path):
    """Ukur geometri: tris, bbox dunia, material, dll. Kembalikan dict."""
    gltf = read_glb(path)
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    mn = [math.inf] * 3
    mx = [-math.inf] * 3
    tris = 0
    used_mats = set()
    skinned = False
    for idx, world in _walk(gltf):
        node = gltf["nodes"][idx]
        if "skin" in node:
            skinned = True
        for prim in meshes[node["mesh"]].get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            pos = prim.get("attributes", {}).get("POSITION")
            if pos is None:
                continue
            acc = accessors[pos]
            if "min" in acc and "max" in acc:
                lo, hi = acc["min"], acc["max"]
                for cx in (lo[0], hi[0]):
                    for cy in (lo[1], hi[1]):
                        for cz in (lo[2], hi[2]):
                            p = _xform(world, (cx, cy, cz))
                            for a in range(3):
                                mn[a] = min(mn[a], p[a])
                                mx[a] = max(mx[a], p[a])
            if "indices" in prim:
                tris += accessors[prim["indices"]]["count"] // 3
            else:
                tris += acc["count"] // 3
            if "material" in prim:
                used_mats.add(prim["material"])
    mats = gltf.get("materials", [])
    names = [mats[i].get("name", "") for i in sorted(used_mats) if i < len(mats)]
    has_box = mn[0] != math.inf
    return {
        "tris": tris,
        "bbox_min": mn if has_box else None,
        "bbox_max": mx if has_box else None,
        "height": (mx[1] - mn[1]) if has_box else None,
        "materials": names,
        "images": len(gltf.get("images", [])),
        "animations": len(gltf.get("animations", [])),
        "skinned": skinned,
        "file_size": os.path.getsize(path),
        "extensions_required": list(gltf.get("extensionsRequired", [])),
    }


def check_pawn(path):
    """Kembalikan (info, [(level, pesan), ...])."""
    try:
        info = analyze(path)
    except (ValueError, OSError, KeyError, IndexError, json.JSONDecodeError) as e:
        return None, [(FAIL, "GLB tidak bisa dibaca: %s" % e)]
    return info, check_info(info)


def check_info(info):
    """Terapkan aturan standar pion pada dict hasil analyze() (atau dibuat dari scene Blender).

    Kunci yang dipakai: tris, bbox_min, bbox_max, height, materials,
    file_size (opsional; None = lewati cek ukuran), extensions_required (opsional).
    Koordinat dalam ruang glTF (Y atas). Kembalikan list [(level, pesan)].
    """
    res = []
    size = info.get("file_size")
    if size is None:
        pass
    elif size > SIZE_FAIL:
        res.append((FAIL, "ukuran %.0f KB terlalu besar (maks %d KB)" % (size / 1024, SIZE_FAIL // 1024)))
    elif size > SIZE_WARN:
        res.append((WARN, "ukuran %.0f KB melebihi target %d KB" % (size / 1024, SIZE_WARN // 1024)))
    else:
        res.append((OK, "ukuran %.0f KB" % (size / 1024)))

    t = info["tris"]
    if t == 0:
        res.append((FAIL, "tidak ada segitiga (mesh kosong)"))
    elif t > TRIS_FAIL:
        res.append((FAIL, "%d tris, jauh melebihi batas %d" % (t, TRIS_WARN)))
    elif t >= TRIS_WARN:
        res.append((WARN, "%d tris, batas %d" % (t, TRIS_WARN)))
    else:
        res.append((OK, "%d tris" % t))

    if info["height"] is None:
        res.append((WARN, "bounding box tidak tersedia (accessor tanpa min/max)"))
    else:
        h = info["height"]
        fp = max(info["bbox_max"][0] - info["bbox_min"][0], info["bbox_max"][2] - info["bbox_min"][2])
        if h < 0.05 or fp < 0.05:
            res.append((FAIL, "model nyaris kosong (tinggi %.3f, jejak %.3f)" % (h, fp)))
        else:
            sc = max(FIT_MIN, min(FIT_MAX, min(FIT_TARGET_H / h, FIT_MAX_FOOTPRINT / fp)))
            final_h = h * sc
            info["fit_scale"] = sc
            info["final_height"] = final_h
            if abs(final_h - FIT_TARGET_H) > 0.2 * FIT_TARGET_H:
                res.append((WARN, "tinggi %.2f, jejak %.2f: game menskalakan x%.2f -> %.2f (target %.2f); di luar jangkauan auto-fit"
                            % (h, fp, sc, final_h, FIT_TARGET_H)))
            else:
                res.append((OK, "tinggi %.2f, jejak %.2f -> auto-fit x%.2f jadi %.2f" % (h, fp, sc, final_h)))
            if abs(h - TARGET_HEIGHT) > HEIGHT_TOL_WARN:
                res.append((INFO, "tinggi mentah %.2f != standar postprocess %.1f (tidak masalah, game auto-fit)" % (h, TARGET_HEIGHT)))
        miny = info["bbox_min"][1]
        if abs(miny) > PIVOT_Y_TOL:
            res.append((WARN, "pivot bukan di kaki: dasar model di y=%.2f (harus 0)" % miny))
        else:
            res.append((OK, "dasar di y=%.2f" % miny))
        cx = (info["bbox_min"][0] + info["bbox_max"][0]) / 2
        cz = (info["bbox_min"][2] + info["bbox_max"][2]) / 2
        if abs(cx) > PIVOT_XZ_TOL or abs(cz) > PIVOT_XZ_TOL:
            res.append((WARN, "model tidak di tengah pivot (x=%.2f, z=%.2f)" % (cx, cz)))
        else:
            res.append((OK, "model terpusat di pivot"))

    low = [m.strip().lower() for m in info["materials"]]
    tint = [m for m in info["materials"] if m.strip().lower() in TINT_ALL]
    if not tint:
        res.append((WARN, "tidak ada material yang diwarnai tim (butuh salah satu: TeamPrimary/TeamAccent/TeamGlow); ada: %s"
                    % (", ".join(info["materials"]) or "-")))
    elif not any(m in TINT_PRIMARY for m in low):
        res.append((WARN, "TeamPrimary tidak ada; diwarnai via: %s" % ", ".join(tint)))
    else:
        extra = [m for m in TEAM_MATERIALS if m.lower() not in low]
        res.append((OK, "material tim: %s" % ", ".join(tint)))
        if extra:
            res.append((INFO, "slot opsional tidak ada: %s" % ", ".join(extra)))

    if info.get("extensions_required"):
        res.append((WARN, "extensionsRequired: %s (Godot bisa gagal memuat)" % ", ".join(info["extensions_required"])))
    res.append((INFO, "hadap +Z tidak bisa dicek otomatis; periksa visual"))
    return res
