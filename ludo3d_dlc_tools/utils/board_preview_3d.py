"""board_preview_3d.py — Builder 3D 1:1 papan Ludo di Blender (selaras LudoBoardBuilder.gd).

Menggunakan bmesh agar seluruh papan 15x15 (52 ubin lintasan, 20 tangga home, 4 markas
bertingkat + soket pion + arena dadu + tangga + bendera + dekor sudut, monumen tengah,
4 lounge kafe, serta props pulau & ring) terbangun dalam <0.2 detik dengan skala 1:1.
"""
import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import ludo_board

TILE_STEP = 1.05
BOARD_ORIGIN_OFFSET = 7.0

TRACK_GRID = (
    (1, 6), (2, 6), (3, 6), (4, 6), (5, 6),
    (6, 5), (6, 4), (6, 3), (6, 2), (6, 1), (6, 0),
    (7, 0), (8, 0),
    (8, 1), (8, 2), (8, 3), (8, 4), (8, 5),
    (9, 6), (10, 6), (11, 6), (12, 6), (13, 6), (14, 6),
    (14, 7), (14, 8),
    (13, 8), (12, 8), (11, 8), (10, 8), (9, 8),
    (8, 9), (8, 10), (8, 11), (8, 12), (8, 13), (8, 14),
    (7, 14), (6, 14),
    (6, 13), (6, 12), (6, 11), (6, 10), (6, 9),
    (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
    (0, 7), (0, 6),
)

START_TRACK_INDEX = (0, 13, 26, 39)

HOME_LANES = (
    ((1, 7), (2, 7), (3, 7), (4, 7), (5, 7)),
    ((7, 1), (7, 2), (7, 3), (7, 4), (7, 5)),
    ((13, 7), (12, 7), (11, 7), (10, 7), (9, 7)),
    ((7, 13), (7, 12), (7, 11), (7, 10), (7, 9)),
)

YARD_ORIGINS = ((0, 0), (9, 0), (9, 9), (0, 9))
YARD_SLOT_OFFSETS = ((-1.82, -1.82), (1.82, -1.82), (-1.82, 1.82), (1.82, 1.82))
FLAG_CORNERS = (
    ((-2.52, -2.52), math.radians(-35.0)),
    ((2.52, -2.52), math.radians(-145.0)),
    ((2.52, 2.52), math.radians(145.0)),
    ((-2.52, 2.52), math.radians(35.0)),
)


def _g2b(gx, gy, gz):
    """Konversi koordinat Godot (X, Y-up, Z-forward) ke Blender (X, -Z, Y-up)."""
    return Vector((float(gx), -float(gz), float(gy)))


def _grid_g(col, row, gy):
    return ((float(col) - BOARD_ORIGIN_OFFSET) * TILE_STEP, gy, (float(row) - BOARD_ORIGIN_OFFSET) * TILE_STEP)


def _darken(rgb, amt):
    k = max(0.0, 1.0 - amt)
    return (rgb[0] * k, rgb[1] * k, rgb[2] * k)


def _lighten(rgb, amt):
    return (
        min(1.0, rgb[0] + (1.0 - rgb[0]) * amt),
        min(1.0, rgb[1] + (1.0 - rgb[1]) * amt),
        min(1.0, rgb[2] + (1.0 - rgb[2]) * amt),
    )


def _lerp(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t)


def _make_mat(name, rgb, rough=0.45, metal=0.12, emit=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = float(rough)
        bsdf.inputs["Metallic"].default_value = float(metal)
        if emit > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(emit)
    mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    return mat


class _MeshGroup:
    """Kumpulkan banyak primitif ke satu Mesh Blender dengan multi-material cepat."""

    def __init__(self, name, collection):
        self.name = name
        self.collection = collection
        self.bm = bmesh.new()
        self.mats = []
        self.mat_map = {}

    def _mat_idx(self, mat):
        mid = self.mat_map.get(mat.name)
        if mid is None:
            mid = len(self.mats)
            self.mats.append(mat)
            self.mat_map[mat.name] = mid
        return mid

    def _assign_mat(self, verts, mat):
        idx = self._mat_idx(mat)
        vset = set(verts)
        for f in self.bm.faces:
            if f.verts and f.verts[0] in vset:
                f.material_index = idx

    def _xf(self, gx, gy, gz, rot_b=(0.0, 0.0, 0.0), scale_b=(1.0, 1.0, 1.0)):
        t = Matrix.Translation(_g2b(gx, gy, gz))
        r = Euler(rot_b, "XYZ").to_matrix().to_4x4()
        s = Matrix.Diagonal((scale_b[0], scale_b[1], scale_b[2], 1.0))
        return t @ r @ s

    def add_box(self, gx, gy, gz, sx, sy, sz, mat, rot_b=(0.0, 0.0, 0.0)):
        """Kotak ukuran Godot (sx, sy-height, sz) pada pusat Godot (gx, gy, gz)."""
        m = self._xf(gx, gy, gz, rot_b=rot_b, scale_b=(sx, sz, sy))
        ret = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._assign_mat(ret["verts"], mat)

    def add_cyl(self, gx, gy, gz, r_top, r_bot, height, mat, segs=16, rot_b=(0.0, 0.0, 0.0)):
        m = self._xf(gx, gy, gz, rot_b=rot_b)
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=int(segs),
            radius1=float(r_bot), radius2=float(r_top), depth=float(height), matrix=m,
        )
        self._assign_mat(ret["verts"], mat)

    def add_sphere(self, gx, gy, gz, rx, ry, rz, mat, u=14, v=10):
        m = self._xf(gx, gy, gz, scale_b=(rx, rz, ry))
        ret = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1.0, matrix=m)
        self._assign_mat(ret["verts"], mat)

    def add_torus(self, gx, gy, gz, r_in, r_out, mat, major_segs=24, minor_segs=8, rot_b=(0.0, 0.0, 0.0), scale_y=1.0):
        """Torus horizontal (bidang XZ Godot = XY Blender)."""
        R = 0.5 * (r_in + r_out)
        r = max(0.01, 0.5 * (r_out - r_in))
        xf = self._xf(gx, gy, gz, rot_b=rot_b, scale_b=(1.0, 1.0, scale_y))
        rings = []
        created = []
        for i in range(major_segs):
            th = (2.0 * math.pi * i) / major_segs
            ct, st = math.cos(th), math.sin(th)
            ring = []
            for j in range(minor_segs):
                ph = (2.0 * math.pi * j) / minor_segs
                cp, sp = math.cos(ph), math.sin(ph)
                rr = R + r * cp
                v = self.bm.verts.new(xf @ Vector((rr * ct, rr * st, r * sp)))
                ring.append(v)
                created.append(v)
            rings.append(ring)
        idx = self._mat_idx(mat)
        for i in range(major_segs):
            r0 = rings[i]
            r1 = rings[(i + 1) % major_segs]
            for j in range(minor_segs):
                jn = (j + 1) % minor_segs
                try:
                    f = self.bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
                    f.material_index = idx
                except ValueError:
                    pass

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.mats:
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        self.collection.objects.link(obj)
        return obj


def _add_stupa(grp, ox, oy, oz, stone_rgb, accent_rgb, s=1.0):
    sm = _make_mat("LB_StupaStone", stone_rgb, 0.78, 0.08)
    dm = _make_mat("LB_StupaDark", _darken(stone_rgb, 0.24), 0.82, 0.08)
    gm = _make_mat("LB_StupaGold", accent_rgb, 0.26, 0.72, 0.45)
    grp.add_box(ox, oy + 0.12 * s, oz, 1.65 * s, 0.24 * s, 1.65 * s, dm)
    grp.add_box(ox, oy + 0.35 * s, oz, 1.32 * s, 0.22 * s, 1.32 * s, sm)
    grp.add_cyl(ox, oy + 0.55 * s, oz, 0.62 * s, 0.72 * s, 0.18 * s, dm, 16)
    grp.add_cyl(ox, oy + 0.92 * s, oz, 0.36 * s, 0.58 * s, 0.58 * s, sm, 16)
    grp.add_sphere(ox, oy + 1.20 * s, oz, 0.38 * s, 0.23 * s, 0.38 * s, sm, 14, 10)
    grp.add_torus(ox, oy + 1.24 * s, oz, 0.34 * s, 0.44 * s, gm, 18, 6, scale_y=0.45)
    grp.add_box(ox, oy + 1.46 * s, oz, 0.32 * s, 0.20 * s, 0.32 * s, dm)
    grp.add_cyl(ox, oy + 1.84 * s, oz, 0.04 * s, 0.14 * s, 0.56 * s, sm, 12)
    grp.add_sphere(ox, oy + 2.16 * s, oz, 0.10 * s, 0.10 * s, 0.10 * s, gm, 10, 8)


def _add_rumah_adat(grp, ox, oy, oz, wood_rgb, roof_rgb, accent_rgb, s=1.0):
    wm = _make_mat("LB_RumahWood", wood_rgb, 0.62, 0.10)
    dw = _make_mat("LB_RumahDarkW", _darken(wood_rgb, 0.30), 0.68, 0.10)
    rm = _make_mat("LB_RumahRoof", roof_rgb, 0.56, 0.16)
    gm = _make_mat("LB_RumahGold", accent_rgb, 0.25, 0.72, 0.55)
    lm = _make_mat("LB_RumahLantern", (1.0, 0.82, 0.38), 0.15, 0.10, 1.85)
    grp.add_box(ox, oy + 0.11 * s, oz, 1.56 * s, 0.22 * s, 1.36 * s, dw)
    for px, pz in ((-0.54, -0.46), (0.54, -0.46), (0.54, 0.46), (-0.54, 0.46)):
        grp.add_cyl(ox + px * s, oy + 0.60 * s, oz + pz * s, 0.08 * s, 0.10 * s, 0.76 * s, wm, 10)
    grp.add_box(ox, oy + 0.48 * s, oz, 0.86 * s, 0.52 * s, 0.72 * s, wm)
    grp.add_sphere(ox, oy + 0.78 * s, oz, 0.16 * s, 0.12 * s, 0.16 * s, lm, 10, 8)
    grp.add_cyl(ox, oy + 1.14 * s, oz, 0.58 * s, 1.18 * s, 0.44 * s, rm, 4, rot_b=(0.0, 0.0, math.radians(45.0)))
    grp.add_cyl(ox, oy + 1.58 * s, oz, 0.06 * s, 0.64 * s, 0.54 * s, rm, 4, rot_b=(0.0, 0.0, math.radians(45.0)))
    for sgn in (-1.0, 1.0):
        grp.add_cyl(ox + sgn * 0.78 * s, oy + 1.56 * s, oz, 0.02 * s, 0.22 * s, 0.72 * s, rm, 6, rot_b=(0.0, math.radians(sgn * 28.0), 0.0))
        grp.add_sphere(ox + sgn * 0.94 * s, oy + 1.88 * s, oz, 0.07 * s, 0.07 * s, 0.07 * s, gm, 8, 6)
    grp.add_sphere(ox, oy + 1.92 * s, oz, 0.11 * s, 0.11 * s, 0.11 * s, gm, 10, 8)


def _add_lollipop(grp, ox, oy, oz, candy_rgb, swirl_rgb, s=1.0):
    stm = _make_mat("LB_LolliStick", (0.96, 0.95, 0.98), 0.24, 0.05)
    cm = _make_mat("LB_LolliCandy", candy_rgb, 0.16, 0.12, 0.32)
    swm = _make_mat("LB_LolliSwirl", swirl_rgb, 0.14, 0.14, 0.42)
    fm = _make_mat("LB_LolliFrost", (1.0, 0.96, 0.99), 0.18, 0.08, 0.24)
    grp.add_cyl(ox, oy + 0.52 * s, oz, 0.09 * s, 0.09 * s, 1.05 * s, stm, 12)
    grp.add_torus(ox, oy + 0.94 * s, oz, 0.09 * s, 0.20 * s, swm, 14, 6)
    grp.add_cyl(ox, oy + 1.56 * s, oz, 0.66 * s, 0.66 * s, 0.24 * s, cm, 20, rot_b=(math.radians(90.0), 0.0, 0.0))
    grp.add_torus(ox, oy + 1.56 * s, oz, 0.58 * s, 0.72 * s, fm, 20, 6, rot_b=(math.radians(90.0), 0.0, 0.0))


def _add_sky_tower(grp, ox, oy, oz, base_rgb, glow_rgb, s=1.0):
    bm = _make_mat("LB_SkyTower", base_rgb, 0.22, 0.55)
    gm = _make_mat("LB_SkyGlow", glow_rgb, 0.15, 0.30, 1.85)
    for rb, rt, h, yc in ((0.72, 0.56, 0.34, 0.17), (0.50, 0.34, 0.62, 0.65), (0.28, 0.12, 0.78, 1.35)):
        grp.add_cyl(ox, oy + yc * s, oz, rt * s, rb * s, h * s, bm, 8)
    for ry in (0.42, 0.96, 1.48):
        rr = (0.64 - (ry - 0.42) * 0.28) * s
        grp.add_torus(ox, oy + ry * s, oz, max(0.12 * s, rr - 0.05 * s), max(0.18 * s, rr + 0.05 * s), gm, 16, 6)
    grp.add_sphere(ox, oy + 1.94 * s, oz, 0.22 * s, 0.22 * s, 0.22 * s, gm, 12, 8)


def _add_tesla_coil(grp, ox, oy, oz, cop_rgb, plasma_rgb, s=1.0):
    cm = _make_mat("LB_TeslaCop", cop_rgb, 0.26, 0.85, 0.12)
    dm = _make_mat("LB_TeslaDark", _darken(cop_rgb, 0.45), 0.38, 0.65)
    pm = _make_mat("LB_TeslaPlasma", plasma_rgb, 0.10, 0.20, 2.2)
    grp.add_cyl(ox, oy + 0.18 * s, oz, 0.52 * s, 0.66 * s, 0.36 * s, dm, 14)
    grp.add_cyl(ox, oy + 0.96 * s, oz, 0.16 * s, 0.20 * s, 1.28 * s, cm, 12)
    for ci in range(4):
        ro = (0.48 - ci * 0.05) * s
        grp.add_torus(ox, oy + (0.52 + ci * 0.28) * s, oz, ro - 0.07 * s, ro, cm, 16, 6)
    grp.add_sphere(ox, oy + 1.76 * s, oz, 0.30 * s, 0.30 * s, 0.30 * s, pm, 12, 10)


def _add_royal_pillar(grp, ox, oy, oz, marble_rgb, gold_rgb, s=1.0):
    mm = _make_mat("LB_RoyalMarble", marble_rgb, 0.24, 0.18)
    gm = _make_mat("LB_RoyalGold", gold_rgb, 0.18, 0.88, 0.45)
    grp.add_box(ox, oy + 0.15 * s, oz, 0.95 * s, 0.30 * s, 0.95 * s, gm)
    grp.add_cyl(ox, oy + 0.85 * s, oz, 0.30 * s, 0.34 * s, 1.15 * s, mm, 12)
    grp.add_box(ox, oy + 1.52 * s, oz, 0.86 * s, 0.22 * s, 0.86 * s, gm)
    grp.add_sphere(ox, oy + 1.82 * s, oz, 0.22 * s, 0.22 * s, 0.22 * s, gm, 10, 8)


def _add_neon_pylon(grp, ox, oy, oz, body_rgb, neon_rgb, s=1.0):
    bm = _make_mat("LB_NeonBody", body_rgb, 0.28, 0.52)
    nm = _make_mat("LB_NeonStrip", neon_rgb, 0.12, 0.25, 2.0)
    grp.add_box(ox, oy + 0.78 * s, oz, 0.56 * s, 1.55 * s, 0.56 * s, bm)
    for sy in (0.45, 0.95, 1.42):
        grp.add_box(ox, oy + sy * s, oz, 0.64 * s, 0.10 * s, 0.64 * s, nm)


def build_board_3d_preview(context, data):
    """Bangun replika 1:1 papan Ludo 3D di koleksi 'LudoBoard_Preview'."""
    col_name = "LudoBoard_Preview"
    old_col = bpy.data.collections.get(col_name)
    if old_col:
        for obj in list(old_col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old_col)

    col = bpy.data.collections.new(col_name)
    context.scene.collection.children.link(col)

    b = data.get("board") or {}
    env = data.get("environment") or {}
    rules = data.get("rules") or {}

    frame_rgb = ludo_board.hex_to_rgb(b.get("frame_color"), (0.10, 0.16, 0.28))
    trim_rgb = ludo_board.hex_to_rgb(b.get("trim_color"), (0.16, 0.86, 1.0))
    tile_rgb = ludo_board.hex_to_rgb(b.get("tile_color"), (0.93, 0.96, 1.0))
    tile_alt_rgb = ludo_board.hex_to_rgb(b.get("tile_alt_color"), (0.84, 0.89, 0.98))
    star_rgb = ludo_board.hex_to_rgb(b.get("star_color"), (1.0, 0.85, 0.30))
    center_rgb = ludo_board.hex_to_rgb(b.get("center_color"), (0.11, 0.20, 0.40))
    crown_rgb = ludo_board.hex_to_rgb(b.get("crown_color"), (1.0, 0.78, 0.14))
    tile_h = float(b.get("tile_height") or 0.24)
    glow_e = float(b.get("glow_intensity") or 1.2)
    yard_elev = max(0.0, min(0.85, float(b.get("yard_elevation") if b.get("yard_elevation") is not None else 0.42)))
    home_step_rise = max(0.02, min(0.30, float(b.get("home_step_rise") if b.get("home_step_rise") is not None else 0.05)))
    center_style = str(b.get("center_style") or "blackhole").strip().lower()
    yard_deco = str(b.get("yard_deco") or "").strip().lower()
    lounge_enabled = bool(b.get("lounge_enabled", True))
    safe_stars = set(int(v) for v in (rules.get("safe_stars") or (0, 8, 13, 21, 26, 34, 39, 47)))

    raw_teams = b.get("team_colors") or []
    def_teams = ((0.91, 0.29, 0.37), (0.23, 0.56, 0.95), (0.20, 0.77, 0.44), (0.96, 0.77, 0.27))
    team_rgbs = [
        ludo_board.hex_to_rgb(raw_teams[i], def_teams[i]) if i < len(raw_teams) else def_teams[i]
        for i in range(4)
    ]

    # 1. Rangka & Trim Neon (1:1 board_span = 15 * 1.05 + 1.4 = 17.15)
    g_base = _MeshGroup("Board_BaseAndTrim", col)
    board_span = 15.0 * TILE_STEP + 1.4
    m_frame = _make_mat("LB_Frame", frame_rgb, 0.38, 0.42)
    m_trim = _make_mat("LB_Trim", trim_rgb, 0.20, 0.10, glow_e)
    g_base.add_box(0.0, -0.46, 0.0, board_span, 0.90, board_span, m_frame)
    for side_i in range(4):
        if side_i < 2:
            z_off = (board_span * 0.5 + 0.04) * (1.0 if side_i == 0 else -1.0)
            g_base.add_box(0.0, -0.06, z_off, board_span + 0.16, 0.14, 0.16, m_trim)
        else:
            x_off = (board_span * 0.5 + 0.04) * (1.0 if side_i == 2 else -1.0)
            g_base.add_box(x_off, -0.06, 0.0, 0.16, 0.14, board_span + 0.16, m_trim)
    g_base.finalize()

    # 2. 52 Petak Jalur Keliling + Bintang Aman + Panah Start
    g_track = _MeshGroup("Board_Track52", col)
    m_tile_a = _make_mat("LB_TileA", tile_rgb, 0.52, 0.06)
    m_tile_b = _make_mat("LB_TileB", tile_alt_rgb, 0.56, 0.06)
    m_star = _make_mat("LB_Star", star_rgb, 0.24, 0.58, 0.35)
    m_team_tiles = [_make_mat("LB_TeamTile_%d" % i, team_rgbs[i], 0.36, 0.12, 0.08) for i in range(4)]

    for idx, (cx, cz) in enumerate(TRACK_GRID):
        wx, wy, wz = _grid_g(cx, cz, tile_h * 0.5)
        st_idx = START_TRACK_INDEX.index(idx) if idx in START_TRACK_INDEX else -1
        mat = m_team_tiles[st_idx] if st_idx >= 0 else (m_tile_a if idx % 2 == 0 else m_tile_b)
        g_track.add_box(wx, wy, wz, TILE_STEP * 0.88, tile_h, TILE_STEP * 0.88, mat)
        if idx in safe_stars:
            g_track.add_cyl(wx, tile_h + 0.035, wz, 0.28, 0.32, 0.07, m_star, segs=5)
    g_track.finalize()

    # 3. 4x5 Petak Jalur Pulang Menanjak (home_step_rise)
    g_home = _MeshGroup("Board_HomeLanes", col)
    for ti in range(4):
        lmat = _make_mat("LB_HomeLane_%d" % ti, team_rgbs[ti], 0.34, 0.14, 0.10)
        for step_i, (cx, cz) in enumerate(HOME_LANES[ti]):
            h_cur = tile_h + 0.03 + float(step_i + 1) * home_step_rise
            wx, _, wz = _grid_g(cx, cz, 0.0)
            g_home.add_box(wx, h_cur * 0.5, wz, TILE_STEP * 0.88, h_cur, TILE_STEP * 0.88, lmat)
    g_home.finalize()

    # 4. 4 Markas Yard Bertingkat + Rim + 16 Soket Pion + Arena Dadu + Tangga + Bendera + Dekor Sudut
    g_yards = _MeshGroup("Board_Yards", col)
    g_decos = _MeshGroup("Board_YardFlagsAndDecos", col)
    m_rim = _make_mat("LB_YardRim", (0.90, 0.92, 0.96), 0.80, 0.0)
    m_pole = _make_mat("LB_FlagPole", (0.86, 0.90, 0.96), 0.22, 0.68, 0.12)
    m_ped = _make_mat("LB_FlagPed", (0.62, 0.66, 0.72), 0.30, 0.55)

    step_dirs = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))
    for ti in range(4):
        ox_g, oz_g = YARD_ORIGINS[ti]
        tc = team_rgbs[ti]
        yx = (float(ox_g) + 2.5 - BOARD_ORIGIN_OFFSET) * TILE_STEP
        yz = (float(oz_g) + 2.5 - BOARD_ORIGIN_OFFSET) * TILE_STEP
        yard_h = tile_h + yard_elev + 0.08

        m_yo = _make_mat("LB_YardOuter_%d" % ti, tc, 0.84, 0.0)
        m_yf = _make_mat("LB_YardFloor_%d" % ti, _darken(tc, 0.10), 0.88, 0.0)
        m_sk = _make_mat("LB_YardSock_%d" % ti, _darken(tc, 0.40), 0.86, 0.0)
        m_dp = _make_mat("LB_DicePad_%d" % ti, _darken(tc, 0.26), 0.92, 0.0)
        m_dr = _make_mat("LB_DiceRing_%d" % ti, _lighten(tc, 0.32), 0.72, 0.04, 0.14)
        m_st = _make_mat("LB_Stair_%d" % ti, _lighten(tc, 0.14), 0.82, 0.0)

        g_yards.add_box(yx, yard_h * 0.5, yz, TILE_STEP * 5.82, yard_h, TILE_STEP * 5.82, m_yo)
        g_yards.add_box(yx, yard_h + 0.015, yz, TILE_STEP * 4.92, 0.05, TILE_STEP * 4.92, m_rim)
        g_yards.add_box(yx, yard_h + 0.025, yz, TILE_STEP * 4.56, 0.06, TILE_STEP * 4.56, m_yf)

        for sx, sz in YARD_SLOT_OFFSETS:
            g_yards.add_cyl(yx + sx, yard_h + 0.04, yz + sz, 0.42, 0.46, 0.07, m_sk, 18)

        g_yards.add_cyl(yx, yard_h + 0.056, yz, 1.04, 1.08, 0.02, m_dp, 24)
        g_yards.add_torus(yx, yard_h + 0.062, yz, 1.02, 1.10, m_dr, 24, 8)

        # Tangga 3 anak tangga turun menuju petak START
        if yard_elev > 0.08:
            scx, scz = TRACK_GRID[START_TRACK_INDEX[ti]]
            swx, _, swz = _grid_g(scx, scz, 0.0)
            sdx, sdz = step_dirs[ti]
            for si in range(3):
                sh = tile_h + yard_elev * (float(si + 1) / 3.0)
                off_d = 0.42 + float(si) * 0.18
                if abs(sdz) > 0.5:
                    g_yards.add_box(swx + sdx * off_d, sh * 0.5, swz + sdz * off_d, TILE_STEP * 0.78, sh, 0.22, m_st)
                else:
                    g_yards.add_box(swx + sdx * off_d, sh * 0.5, swz + sdz * off_d, 0.22, sh, TILE_STEP * 0.78, m_st)

        # Bendera markas di sudut luar
        (fx, fz), fyaw = FLAG_CORNERS[ti]
        g_decos.add_cyl(yx + fx, yard_h + 0.08, yz + fz, 0.16, 0.24, 0.16, m_ped, 12)
        g_decos.add_cyl(yx + fx, yard_h + 1.08, yz + fz, 0.042, 0.056, 2.05, m_pole, 10)
        g_decos.add_sphere(yx + fx, yard_h + 2.14, yz + fz, 0.095, 0.095, 0.095, m_pole, 10, 8)
        m_flag = _make_mat("LB_FlagCloth_%d" % ti, tc, 0.34, 0.06, 0.16)
        dx_c = math.cos(fyaw) * 0.48
        dz_c = -math.sin(fyaw) * 0.48
        g_decos.add_box(yx + fx + dx_c, yard_h + 1.72, yz + fz + dz_c, 0.96, 0.58, 0.05, m_flag, rot_b=(0.0, 0.0, fyaw))

        # Dekorasi 3 sudut markas lainnya
        if yard_deco and yard_deco != "none":
            for ci_d in range(4):
                if ci_d == ti:
                    continue
                (dcx, dcz), _ = FLAG_CORNERS[ci_d]
                dx, dy, dz = yx + dcx * 0.95, yard_h, yz + dcz * 0.95
                if yard_deco == "stupa":
                    _add_stupa(g_decos, dx, dy, dz, _lerp(tile_alt_rgb, tc, 0.16), crown_rgb, 0.34)
                elif yard_deco == "rumah_adat":
                    _add_rumah_adat(g_decos, dx, dy, dz, _lighten(frame_rgb, 0.18), _darken(tc, 0.28), crown_rgb, 0.32)
                elif yard_deco == "lollipop":
                    _add_lollipop(g_decos, dx, dy, dz, tc, crown_rgb, 0.42)
                elif yard_deco == "sky_tower":
                    _add_sky_tower(g_decos, dx, dy, dz, _lighten(frame_rgb, 0.18), trim_rgb, 0.42)
                elif yard_deco == "tesla_coil":
                    _add_tesla_coil(g_decos, dx, dy, dz, trim_rgb, star_rgb, 0.42)
                elif yard_deco == "royal_pillar":
                    _add_royal_pillar(g_decos, dx, dy, dz, tile_rgb, crown_rgb, 0.44)
                elif yard_deco == "neon_pylon":
                    _add_neon_pylon(g_decos, dx, dy, dz, _lighten(frame_rgb, 0.12), _lerp(trim_rgb, tc, 0.45), 0.44)

    g_yards.finalize()
    g_decos.finalize()

    # 5. Panggung Tengah + Monumen Tengah (1:1)
    g_ctr = _MeshGroup("Board_CenterMonument", col)
    center_h = tile_h + max(0.30, home_step_rise * 5.0 + 0.14)
    m_ctr = _make_mat("LB_Center", center_rgb, 0.36, 0.28, 0.14)
    g_ctr.add_box(0.0, center_h * 0.5, 0.0, TILE_STEP * 2.95, center_h, TILE_STEP * 2.95, m_ctr)
    if home_step_rise >= 0.12:
        m_ctr_d = _make_mat("LB_CenterStep", _darken(center_rgb, 0.18), 0.52, 0.12)
        g_ctr.add_box(0.0, center_h * 0.28, 0.0, TILE_STEP * 3.35, center_h * 0.56, TILE_STEP * 3.35, m_ctr_d)

    if center_style == "stupa":
        _add_stupa(g_ctr, 0.0, center_h, 0.0, _lighten(center_rgb, 0.24), crown_rgb, 1.08)
    elif center_style == "rumah_adat":
        _add_rumah_adat(g_ctr, 0.0, center_h, 0.0, _lighten(center_rgb, 0.16), _lighten(frame_rgb, 0.08), crown_rgb, 1.08)
    elif center_style == "lollipop":
        _add_lollipop(g_ctr, 0.0, center_h + 0.06, 0.0, trim_rgb, crown_rgb, 1.12)
    elif center_style == "sky_tower":
        _add_sky_tower(g_ctr, 0.0, center_h + 0.04, 0.0, _lighten(center_rgb, 0.22), trim_rgb, 1.10)
    elif center_style == "tesla_coil":
        _add_tesla_coil(g_ctr, 0.0, center_h + 0.04, 0.0, trim_rgb, star_rgb, 1.12)
    elif center_style == "blackhole":
        m_core = _make_mat("LB_BHCore", (0.01, 0.01, 0.04), 0.9, 0.0)
        m_rin = _make_mat("LB_BHRingIn", trim_rgb, 0.15, 0.20, 2.2)
        m_rout = _make_mat("LB_BHRingOut", crown_rgb, 0.15, 0.30, 1.9)
        by = center_h + 0.08
        g_ctr.add_sphere(0.0, by, 0.0, 0.54, 0.17, 0.54, m_core, 16, 10)
        g_ctr.add_torus(0.0, by, 0.0, 0.58, 0.84, m_rin, 24, 8, scale_y=0.28)
        g_ctr.add_torus(0.0, by, 0.0, 0.92, 1.08, m_rout, 24, 8, rot_b=(math.radians(14.0), math.radians(-10.0), 0.0), scale_y=0.32)
    else:
        m_cr = _make_mat("LB_Crown", crown_rgb, 0.18, 0.85, 0.55)
        cy = center_h + 0.38
        g_ctr.add_cyl(0.0, cy, 0.0, 0.65, 0.52, 0.42, m_cr, 8)
        for ci in range(5):
            ang = 2.0 * math.pi * ci / 5.0
            g_ctr.add_cyl(math.cos(ang) * 0.48, cy + 0.32, math.sin(ang) * 0.48, 0.03, 0.14, 0.42, m_cr, 6)
    g_ctr.finalize()

    # 6. Chill Cafe Lounge di 4 Sisi Papan
    if lounge_enabled:
        g_lng = _MeshGroup("Board_CafeLounges", col)
        m_deck = _make_mat("LB_LoungeDeck", _darken(frame_rgb, 0.14), 0.32, 0.50)
        m_wood = _make_mat("LB_LoungeWood", (0.58, 0.40, 0.24), 0.54, 0.04)
        m_tbl = _make_mat("LB_LoungeTbl", (0.42, 0.28, 0.16), 0.45, 0.08)
        m_leg = _make_mat("LB_LoungeLeg", (0.22, 0.25, 0.32), 0.32, 0.65)
        lounge_defs = (
            (0, -9.95, -4.725, -9.25, (-6.08, -3.38), -10.15, (-6.75, -5.40, -4.05, -2.70)),
            (1, 9.95, -4.725, 9.25, (-6.08, -3.38), 10.15, (-6.75, -5.40, -4.05, -2.70)),
            (2, 9.95, 4.725, 9.25, (3.38, 6.08), 10.15, (2.70, 4.05, 5.40, 6.75)),
            (3, -9.95, 4.725, -9.25, (3.38, 6.08), -10.15, (2.70, 4.05, 5.40, 6.75)),
        )
        for lti, lcx, lcz, tx, t_zs, sx, s_zs in lounge_defs:
            ltc = team_rgbs[lti]
            m_lt = _make_mat("LB_LoungeTrim_%d" % lti, ltc, 0.25, 0.15, 0.85)
            m_cush = _make_mat("LB_LoungeCush_%d" % lti, _lighten(ltc, 0.10), 0.72, 0.02)
            g_lng.add_box(lcx, -0.21, lcz, 2.85, 0.42, 6.20, m_deck)
            g_lng.add_box(lcx, -0.02, lcz, 2.92, 0.08, 6.26, m_lt)
            back_dx = -0.34 if sx < 0 else 0.34
            for sz in s_zs:
                g_lng.add_box(sx, 0.22, sz, 0.76, 0.14, 0.78, m_wood)
                g_lng.add_box(sx, 0.32, sz, 0.68, 0.09, 0.70, m_cush)
                g_lng.add_box(sx + back_dx, 0.56, sz, 0.12, 0.62, 0.74, m_wood)
            for tz in t_zs:
                g_lng.add_cyl(tx, 0.46, tz, 0.34, 0.32, 0.07, m_tbl, 14)
                g_lng.add_cyl(tx, 0.22, tz, 0.05, 0.18, 0.44, m_leg, 10)
        g_lng.finalize()

    # 7. Props 3D Nyata (island & ring) + Empty Marker untuk Export
    props_arr = data.get("props") or []
    if props_arr:
        g_props = _MeshGroup("Board_Props3D", col)
        for i, pr in enumerate(props_arr):
            if not isinstance(pr, dict):
                continue
            ptype = str(pr.get("type") or "island").strip().lower()
            pos = pr.get("pos") or [0.0, -1.5, 0.0]
            scl = pr.get("scale") or [10.0, 1.0, 10.0]
            px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
            sx, sy, sz = float(scl[0]), float(scl[1]), float(scl[2])
            pcol = ludo_board.hex_to_rgb(pr.get("color"), (0.16, 0.26, 0.48))
            pacc = ludo_board.hex_to_rgb(pr.get("accent"), trim_rgb)
            if ptype == "island":
                m_isl = _make_mat("LB_PropIsland_%d" % i, pcol, 0.55, 0.25)
                g_props.add_cyl(px, py, pz, sx * 0.62, sx * 0.36, sy, m_isl, segs=8)
            elif ptype == "ring":
                m_rng = _make_mat("LB_PropRing_%d" % i, pacc, 0.20, 0.20, 1.4)
                g_props.add_torus(px, py, pz, sx * 0.96, sx, m_rng, major_segs=36, minor_segs=8)
            # Tambahkan Empty marker agar posisi prop tetap terbaca saat Export JSON
            emp = bpy.data.objects.new("LudoProp_%s_%d" % (ptype, i + 1), None)
            emp.empty_display_type = "PLAIN_AXES"
            emp.empty_display_size = 0.5
            emp.location = _g2b(px, py, pz)
            emp.scale = (sx, sz, sy)
            col.objects.link(emp)
        g_props.finalize()

    # 8. Set warna latar World sesuai sky_horizon (opsional, aman di headless)
    if context.scene.world and context.scene.world.use_nodes:
        bg = context.scene.world.node_tree.nodes.get("Background")
        if bg:
            sky_rgb = ludo_board.hex_to_rgb(env.get("sky_horizon"), (0.12, 0.16, 0.24))
            bg.inputs["Color"].default_value = (sky_rgb[0] * 0.45, sky_rgb[1] * 0.45, sky_rgb[2] * 0.45, 1.0)
