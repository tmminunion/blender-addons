"""Operator Katalog Aset (mirip BlenderKit) — muat daftar pion & papan lalu import 1-klik ke viewport."""
import json
import os

import bpy
from bpy.props import StringProperty

from .. import preferences
from ..utils import asset_catalog, ludo_board, naming
from . import common


def _make_mat(name, rgb):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
    return mat


def build_board_3d_preview(context, data):
    """Bangun template mesh 3D papan Ludo di koleksi 'LudoBoard_Preview' agar bisa dilihat & diedit di Blender."""
    col_name = "LudoBoard_Preview"
    old_col = bpy.data.collections.get(col_name)
    if old_col:
        for obj in list(old_col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old_col)

    col = bpy.data.collections.new(col_name)
    context.scene.collection.children.link(col)

    b = data.get("board") or {}
    frame_rgb = ludo_board.hex_to_rgb(b.get("frame_color"), (0.23, 0.20, 0.18))
    trim_rgb = ludo_board.hex_to_rgb(b.get("trim_color"), (0.96, 0.77, 0.26))
    tile_rgb = ludo_board.hex_to_rgb(b.get("tile_color"), (0.93, 0.95, 0.96))
    center_rgb = ludo_board.hex_to_rgb(b.get("center_color"), (0.12, 0.16, 0.23))
    tcols = b.get("team_colors") or ["#ef4444", "#22c55e", "#eab308", "#3b82f6"]
    elev = float(b.get("yard_elevation") or 0.42)

    m_frame = _make_mat("LudoBoard_Frame", frame_rgb)
    m_trim = _make_mat("LudoBoard_Trim", trim_rgb)
    m_tile = _make_mat("LudoBoard_Tile", tile_rgb)
    m_center = _make_mat("LudoBoard_Center", center_rgb)

    def add_box(name, loc, scale, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = context.active_object
        obj.name = name
        obj.scale = scale
        obj.data.materials.append(mat)
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        return obj

    # Alas utama papan (15x15 * 1.05 = 15.75)
    add_box("Board_BaseFrame", (0.0, 0.0, -0.35), (16.4, 16.4, 0.7), m_frame)
    add_box("Board_TrimRim", (0.0, 0.0, 0.02), (16.6, 16.6, 0.08), m_trim)
    add_box("Board_TrackDeck", (0.0, 0.0, 0.06), (15.6, 15.6, 0.06), m_tile)
    add_box("Board_CenterPad", (0.0, 0.0, 0.16), (3.1, 3.1, 0.22), m_center)

    # 4 Markas (Yard) sesuai kuadran 3D Ludo
    yard_offsets = [(-4.725, -4.725), (4.725, -4.725), (4.725, 4.725), (-4.725, 4.725)]
    for idx, (yx, yy) in enumerate(yard_offsets):
        rgb = ludo_board.hex_to_rgb(tcols[idx] if idx < len(tcols) else "#888888")
        ymat = _make_mat("LudoBoard_Team_%d" % idx, rgb)
        add_box("Board_Yard_%d" % idx, (yx, yy, elev * 0.5 + 0.05), (6.1, 6.1, max(0.15, elev)), ymat)

    # Marker prop dari JSON
    for i, pr in enumerate(data.get("props") or []):
        ptype = str(pr.get("type") or "island")
        pos = pr.get("pos") or [0, -1.5, 0]
        scl = pr.get("scale") or [10.0, 1.0, 10.0]
        # Godot (X, Y, Z) -> Blender (X, -Z, Y)
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(float(pos[0]), -float(pos[2]), float(pos[1])))
        emp = context.active_object
        emp.name = "LudoProp_%s_%d" % (ptype, i + 1)
        emp.scale = (float(scl[0]), float(scl[2]), float(scl[1]))
        for c in list(emp.users_collection):
            c.objects.unlink(emp)
        col.objects.link(emp)


class LUDO3D_OT_refresh_library(bpy.types.Operator):
    bl_idname = "ludo3d.refresh_library"
    bl_label = "Muat Katalog Pion & Map"
    bl_description = "Ambil daftar 36+ pion & papan 3D Ludo dari Web Studio & Server DLC"

    def execute(self, context):
        studio_url = preferences.resolve_studio_url(context)
        api_base = preferences.resolve_api_base(context)
        cat, errs = asset_catalog.fetch_catalog(studio_url=studio_url, api_base=api_base)

        pawns_col = context.scene.ludo3d_pawns
        boards_col = context.scene.ludo3d_boards
        pawns_col.clear()
        boards_col.clear()

        for p in cat["pawns"]:
            it = pawns_col.add()
            it.item_id = p["id"]
            it.name = p["name"]
            it.source = p["source"]
            it.url = p["url"]
            it.subtitle = p["subtitle"]

        for b in cat["boards"]:
            it = boards_col.add()
            it.item_id = b["id"]
            it.name = b["name"]
            it.source = b["source"]
            it.url = b["url"]
            it.subtitle = b["subtitle"]

        context.scene.ludo3d.lib_pawn_index = 0
        context.scene.ludo3d.lib_board_index = 0

        msg = "Katalog termuat: %d pion, %d papan" % (len(pawns_col), len(boards_col))
        rep = [("OK", msg)]
        for e in errs:
            rep.append(("WARN", e))
        common.store_report(context, rep)
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_import_catalog_pawn(bpy.types.Operator):
    bl_idname = "ludo3d.import_catalog_pawn"
    bl_label = "Import Pion ke Viewport"
    bl_description = "Unduh .glb pion terpilih dari katalog dan masukkan ke scene Blender untuk di-edit / Save As"

    def execute(self, context):
        s = context.scene.ludo3d
        pawns = context.scene.ludo3d_pawns
        if not pawns or not (0 <= s.lib_pawn_index < len(pawns)):
            self.report({"ERROR"}, "Pilih pion dari daftar katalog terlebih dahulu (klik Muat Katalog).")
            return {"CANCELLED"}

        item = pawns[s.lib_pawn_index]
        try:
            glb_path = asset_catalog.download_cached(item.url, item.item_id + ".glb")
        except Exception as exc:
            self.report({"ERROR"}, "Gagal unduh pion %s: %s" % (item.item_id, exc))
            return {"CANCELLED"}

        bpy.ops.object.select_all(action="DESELECT")
        res = bpy.ops.import_scene.gltf(filepath=glb_path)
        if "FINISHED" not in res:
            self.report({"ERROR"}, "Gagal import GLB ke Blender.")
            return {"CANCELLED"}

        s.pawn_id = item.item_id
        s.dlc_kind = "pawn"
        s.dlc_id = item.item_id
        s.dlc_title = item.name
        common.store_report(context, [
            ("OK", "Pion '%s' (%s) dimuat ke viewport" % (item.name, item.source)),
            ("INFO", "Edit bebas, lalu gunakan Save As (ID Baru) atau Export GLB."),
        ])
        self.report({"INFO"}, "Pion '%s' berhasil di-import!" % item.name)
        return {"FINISHED"}


class LUDO3D_OT_import_catalog_board(bpy.types.Operator):
    bl_idname = "ludo3d.import_catalog_board"
    bl_label = "Muat Template Papan 3D"
    bl_description = "Unduh JSON papan terpilih, isi palet warna, dan tampilkan template 3D-nya di viewport"

    def execute(self, context):
        s = context.scene.ludo3d
        boards = context.scene.ludo3d_boards
        if not boards or not (0 <= s.lib_board_index < len(boards)):
            self.report({"ERROR"}, "Pilih papan dari daftar katalog terlebih dahulu (klik Muat Katalog).")
            return {"CANCELLED"}

        item = boards[s.lib_board_index]
        try:
            json_path = asset_catalog.download_cached(item.url, item.item_id + ".json")
            with open(json_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            self.report({"ERROR"}, "Gagal unduh papan %s: %s" % (item.item_id, exc))
            return {"CANCELLED"}

        b = data.get("board") or {}
        env = data.get("environment") or {}
        s.map_id = str(data.get("id") or item.item_id)
        s.map_title = str(data.get("title") or item.name)
        if b.get("center_style") in ludo_board.CENTER_STYLES:
            s.map_center_style = b["center_style"]
        if b.get("yard_deco") in ludo_board.YARD_DECOS:
            s.map_yard_deco = b["yard_deco"]
        if b.get("yard_elevation") is not None:
            s.map_yard_elevation = float(b["yard_elevation"])
        if b.get("home_step_rise") is not None:
            s.map_home_step_rise = float(b["home_step_rise"])

        s.map_frame_color = ludo_board.hex_to_rgb(b.get("frame_color"), s.map_frame_color)
        s.map_trim_color = ludo_board.hex_to_rgb(b.get("trim_color"), s.map_trim_color)
        s.map_tile_color = ludo_board.hex_to_rgb(b.get("tile_color"), s.map_tile_color)
        s.map_tile_alt_color = ludo_board.hex_to_rgb(b.get("tile_alt_color"), s.map_tile_alt_color)
        s.map_center_color = ludo_board.hex_to_rgb(b.get("center_color"), s.map_center_color)
        s.map_sky_top = ludo_board.hex_to_rgb(env.get("sky_top"), s.map_sky_top)
        s.map_sky_horizon = ludo_board.hex_to_rgb(env.get("sky_horizon"), s.map_sky_horizon)

        tcols = b.get("team_colors") or []
        if len(tcols) >= 4:
            s.map_team_0 = ludo_board.hex_to_rgb(tcols[0], s.map_team_0)
            s.map_team_1 = ludo_board.hex_to_rgb(tcols[1], s.map_team_1)
            s.map_team_2 = ludo_board.hex_to_rgb(tcols[2], s.map_team_2)
            s.map_team_3 = ludo_board.hex_to_rgb(tcols[3], s.map_team_3)

        build_board_3d_preview(context, data)

        s.dlc_kind = "ludo"
        s.dlc_id = s.map_id
        s.dlc_title = s.map_title
        common.store_report(context, [
            ("OK", "Template papan '%s' (%s) dimuat ke viewport!" % (s.map_title, item.source)),
            ("INFO", "Ubah warna/prop lalu Save As ID baru atau Export Papan."),
        ])
        self.report({"INFO"}, "Template papan '%s' dimuat!" % s.map_title)
        return {"FINISHED"}


class LUDO3D_OT_save_as_new_id(bpy.types.Operator):
    bl_idname = "ludo3d.save_as_new_id"
    bl_label = "Save As (ID Baru)"
    bl_description = "Gandakan template aktif dengan ID & Judul baru agar tidak menimpa aset asli"

    new_id: StringProperty(name="ID Baru", description="a-z, 0-9, _ (mis. barong_emas)", default="")
    new_title: StringProperty(name="Judul Baru", default="")

    def invoke(self, context, event):
        s = context.scene.ludo3d
        if s.lib_tab == "BOARDS":
            base_id = s.map_id or "papan"
            base_title = s.map_title or "Papan"
        else:
            base_id = s.pawn_id or "pion"
            base_title = s.dlc_title or base_id.replace("_", " ").title()
        self.new_id = naming.sanitize_id(base_id + "_remix")
        self.new_title = base_title + " Remix"
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        s = context.scene.ludo3d
        clean = naming.sanitize_id(self.new_id)
        if not clean or len(clean) < 2:
            self.report({"ERROR"}, "ID Baru tidak valid (min 2 karakter a-z, 0-9, _).")
            return {"CANCELLED"}
        title = (self.new_title or "").strip() or clean.replace("_", " ").title()
        if s.lib_tab == "BOARDS":
            s.map_id = clean
            s.map_title = title
            s.dlc_kind = "ludo"
        else:
            s.pawn_id = clean
            s.dlc_kind = "pawn"
        s.dlc_id = clean
        s.dlc_title = title
        s.dlc_version = 1
        common.store_report(context, [("OK", "Save As siap: %s ('%s')" % (clean, title))])
        self.report({"INFO"}, "ID diubah ke '%s' (siap Export / Publish)." % clean)
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_refresh_library,
    LUDO3D_OT_import_catalog_pawn,
    LUDO3D_OT_import_catalog_board,
    LUDO3D_OT_save_as_new_id,
)
