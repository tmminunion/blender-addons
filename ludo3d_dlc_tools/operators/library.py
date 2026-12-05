"""Operator Katalog Aset (mirip BlenderKit) — muat daftar pion & papan lalu import 1-klik ke viewport."""
import json

import bpy
from bpy.props import IntProperty, StringProperty

from .. import preferences, previews
from ..utils import asset_catalog, board_preview_3d, ludo_board, naming
from . import common


def build_board_3d_preview(context, data):
    """Bangun replika 1:1 papan Ludo 3D di koleksi 'LudoBoard_Preview'."""
    board_preview_3d.build_board_3d_preview(context, data)


class LUDO3D_OT_refresh_library(bpy.types.Operator):
    bl_idname = "ludo3d.refresh_library"
    bl_label = "Muat Katalog Pion & Map"
    bl_description = "Ambil daftar 40+ pion & 10+ papan 3D Ludo dari Web Studio & Server DLC"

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
            it.thumb = p.get("thumb", "")

        for b in cat["boards"]:
            it = boards_col.add()
            it.item_id = b["id"]
            it.name = b["name"]
            it.source = b["source"]
            it.url = b["url"]
            it.subtitle = b["subtitle"]
            it.thumb = b.get("thumb", "")

        previews.start_prefetch(context)
        context.scene.ludo3d.lib_page = 0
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
    bl_label = "Muat Template Papan 3D (1:1)"
    bl_description = "Unduh JSON papan terpilih, isi palet warna, dan bangun replika 3D 1:1 di viewport"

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
        cs = str(b.get("center_style") or "").strip().lower()
        if cs in ludo_board.CENTER_STYLES:
            s.map_center_style = cs
        yd = str(b.get("yard_deco") or "none").strip().lower() or "none"
        if yd in ludo_board.YARD_DECOS:
            s.map_yard_deco = yd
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
            ("OK", "Papan 1:1 '%s' (%s) dimuat ke viewport!" % (s.map_title, item.source)),
            ("INFO", "Ubah warna/prop lalu Save As ID baru atau Export Papan."),
        ])
        self.report({"INFO"}, "Template papan 1:1 '%s' dimuat!" % s.map_title)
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


CARDS_PER_PAGE = 15  # 5 kolom x 3 baris
CARD_COLUMNS = 5


def _find_index(collection, item_id):
    for i, it in enumerate(collection):
        if it.item_id == item_id:
            return i
    return -1


class LUDO3D_OT_open_catalog(bpy.types.Operator):
    bl_idname = "ludo3d.open_catalog"
    bl_label = "Katalog Pion & Map"
    bl_description = "Buka katalog visual: grid thumbnail pion & papan di tengah layar (klik kartu untuk import)"

    def invoke(self, context, event):
        if not len(context.scene.ludo3d_pawns) and not len(context.scene.ludo3d_boards):
            bpy.ops.ludo3d.refresh_library()
        else:
            previews.start_prefetch(context)
        return context.window_manager.invoke_props_dialog(self, width=980)

    def draw(self, context):
        s = context.scene.ludo3d
        is_pawn = s.lib_tab == "PAWNS"
        kind = "PAWN" if is_pawn else "BOARD"
        col_items = context.scene.ludo3d_pawns if is_pawn else context.scene.ludo3d_boards
        layout = self.layout

        top = layout.row(align=True)
        top.prop(s, "lib_tab", expand=True)
        top.prop(s, "lib_search", text="", icon="VIEWZOOM")

        shown = [it for it in col_items if asset_catalog.matches_query(s.lib_search, it.name, it.item_id, it.source)]
        page, pages, start, end = asset_catalog.paginate(len(shown), s.lib_page, CARDS_PER_PAGE)
        if page != s.lib_page:
            s.lib_page = page

        if not shown:
            box = layout.box()
            box.label(text="Tidak ada aset yang cocok." if len(col_items) else "Katalog kosong — klik Muat Katalog di panel.", icon="INFO")
        else:
            grid = layout.grid_flow(row_major=True, columns=CARD_COLUMNS, even_columns=True, even_rows=False, align=False)
            for it in shown[start:end]:
                card = grid.box().column(align=True)
                ic = previews.icon_id(kind, it)
                if ic:
                    card.template_icon(icon_value=ic, scale=6.0)
                else:
                    card.template_icon(icon_value=0, scale=6.0)
                    card.label(text="(memuat gambar...)" if previews.is_prefetching() else "(tanpa gambar)")
                card.label(text=it.name or it.item_id)
                is_dlc = (it.source or "").lower().startswith("dlc")
                card.label(text=it.subtitle or it.source, icon="WORLD" if is_dlc else "ASSET_MANAGER")
                op = card.operator("ludo3d.catalog_pick", text="Import" if is_pawn else "Muat Papan", icon="IMPORT")
                op.kind = kind
                op.item_id = it.item_id

        nav = layout.row(align=True)
        left = nav.row(align=True)
        left.enabled = page > 0
        left.operator("ludo3d.catalog_page", text="", icon="TRIA_LEFT").step = -1
        nav.label(text="Halaman %d / %d  ·  %d aset" % (page + 1, pages, len(shown)))
        right = nav.row(align=True)
        right.enabled = page < pages - 1
        right.operator("ludo3d.catalog_page", text="", icon="TRIA_RIGHT").step = 1

    def execute(self, context):
        return {"FINISHED"}


class LUDO3D_OT_catalog_page(bpy.types.Operator):
    bl_idname = "ludo3d.catalog_page"
    bl_label = "Halaman Katalog"
    bl_options = {"INTERNAL"}

    step: IntProperty(default=1)

    def execute(self, context):
        s = context.scene.ludo3d
        s.lib_page = max(0, s.lib_page + self.step)
        return {"FINISHED"}


class LUDO3D_OT_catalog_pick(bpy.types.Operator):
    bl_idname = "ludo3d.catalog_pick"
    bl_label = "Import dari Katalog"
    bl_description = "Import pion / muat template papan yang dipilih dari kartu katalog"
    bl_options = {"INTERNAL"}

    kind: StringProperty(default="PAWN")
    item_id: StringProperty(default="")

    def execute(self, context):
        s = context.scene.ludo3d
        if self.kind == "BOARD":
            idx = _find_index(context.scene.ludo3d_boards, self.item_id)
            if idx < 0:
                self.report({"ERROR"}, "Papan '%s' tidak ada di katalog." % self.item_id)
                return {"CANCELLED"}
            s.lib_tab = "BOARDS"
            s.lib_board_index = idx
            return bpy.ops.ludo3d.import_catalog_board()
        idx = _find_index(context.scene.ludo3d_pawns, self.item_id)
        if idx < 0:
            self.report({"ERROR"}, "Pion '%s' tidak ada di katalog." % self.item_id)
            return {"CANCELLED"}
        s.lib_tab = "PAWNS"
        s.lib_pawn_index = idx
        return bpy.ops.ludo3d.import_catalog_pawn()


CLASSES = (
    LUDO3D_OT_refresh_library,
    LUDO3D_OT_import_catalog_pawn,
    LUDO3D_OT_import_catalog_board,
    LUDO3D_OT_save_as_new_id,
    LUDO3D_OT_open_catalog,
    LUDO3D_OT_catalog_page,
    LUDO3D_OT_catalog_pick,
)
