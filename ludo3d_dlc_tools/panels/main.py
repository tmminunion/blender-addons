import os

import bpy

from .. import mcp_server, preferences
from ..operators.common import LEVEL_ICON


class _Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ludo3D"


def _draw_report(layout, report_str):
    if not report_str:
        return
    box = layout.box()
    box.label(text="Laporan terakhir")
    for line in report_str.split("\n"):
        lvl, _, msg = line.partition("|")
        box.label(text=msg, icon=LEVEL_ICON.get(lvl, "DOT"))


class LUDO3D_UL_catalog_item(bpy.types.UIList):
    """Daftar pion / papan di katalog (mirip BlenderKit)."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        is_dlc = (item.source or "").lower().startswith("dlc")
        ic = "WORLD" if is_dlc else "ASSET_MANAGER"
        if self.layout_type in {"DEFAULT", "COMPACT"}:
            row = layout.row(align=True)
            row.label(text=item.name or item.item_id, icon=ic)
            sub = row.row()
            sub.alignment = "RIGHT"
            sub.label(text=item.source or "")
        elif self.layout_type == "GRID":
            layout.alignment = "CENTER"
            layout.label(text=item.name or item.item_id, icon=ic)


class LUDO3D_PT_main(_Base, bpy.types.Panel):
    bl_label = "Ludo3D DLC Tools"
    bl_idname = "LUDO3D_PT_main"

    def draw(self, context):
        col = self.layout.column(align=True)
        root = preferences.project_dir(context)
        ok = os.path.isfile(os.path.join(root, "project.godot"))
        col.label(text="Project: " + (os.path.basename(root) or root), icon="CHECKMARK" if ok else "ERROR")
        col.label(text="Studio: " + preferences.resolve_studio_url(context).replace("https://", ""), icon="URL")
        mcp_on = mcp_server.RUNTIME.is_running()
        col.label(
            text=("MCP: AKTIF (:%d)" % mcp_server.RUNTIME.port) if mcp_on else "MCP: Mati",
            icon="CHECKMARK" if mcp_on else "RADIOBUT_OFF",
        )


class LUDO3D_PT_library(_Base, bpy.types.Panel):
    bl_label = "Katalog Lokal (Project Godot)"
    bl_idname = "LUDO3D_PT_library"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)

        pawns = context.scene.ludo3d_pawns
        boards = context.scene.ludo3d_boards
        btn_label = (
            "Segarkan Katalog (%d Pion, %d Map)" % (len(pawns), len(boards))
            if (len(pawns) or len(boards))
            else "Muat Katalog Pion & Map"
        )
        col.operator("ludo3d.open_catalog", text="Buka Katalog Visual", icon="ASSET_MANAGER")
        col.operator("ludo3d.refresh_library", text=btn_label, icon="FILE_REFRESH")

        col.separator()
        row = col.row(align=True)
        row.prop(s, "lib_tab", expand=True)

        if s.lib_tab == "PAWNS":
            col.template_list(
                "LUDO3D_UL_catalog_item", "ludo3d_pawns_list",
                context.scene, "ludo3d_pawns", s, "lib_pawn_index", rows=5,
            )
            if pawns and 0 <= s.lib_pawn_index < len(pawns):
                it = pawns[s.lib_pawn_index]
                box = col.box()
                box.label(text="ID: %s (%s)" % (it.item_id, it.source), icon="OBJECT_DATAMODE")
                if it.subtitle:
                    box.label(text=it.subtitle)
            row = col.row(align=True)
            row.operator("ludo3d.import_catalog_pawn", text="Import ke Viewport", icon="IMPORT")
            row.operator("ludo3d.save_as_new_id", text="Save As (ID Baru)", icon="DUPLICATE")
        else:
            col.template_list(
                "LUDO3D_UL_catalog_item", "ludo3d_boards_list",
                context.scene, "ludo3d_boards", s, "lib_board_index", rows=5,
            )
            if boards and 0 <= s.lib_board_index < len(boards):
                it = boards[s.lib_board_index]
                box = col.box()
                box.label(text="ID: %s (%s)" % (it.item_id, it.source), icon="WORLD")
                if it.subtitle:
                    box.label(text=it.subtitle)
            row = col.row(align=True)
            row.operator("ludo3d.import_catalog_board", text="Muat Template 1:1", icon="IMPORT")
            row.operator("ludo3d.save_as_new_id", text="Save As (ID Baru)", icon="DUPLICATE")

        _draw_report(self.layout, s.last_report)


class LUDO3D_PT_mcp(_Base, bpy.types.Panel):
    bl_label = "MCP Bridge (Cloudflare)"
    bl_idname = "LUDO3D_PT_mcp"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)
        running = mcp_server.RUNTIME.is_running()
        port = preferences.resolve_mcp_port(context)
        if running:
            col.label(text="Aktif di 127.0.0.1:%d (+::1)" % mcp_server.RUNTIME.port, icon="CHECKMARK")
            col.operator("ludo3d.mcp_stop", icon="PAUSE")
        else:
            col.label(text="Arahkan Cloudflare Tunnel -> 127.0.0.1:%d" % port, icon="INFO")
            col.operator("ludo3d.mcp_start", icon="PLAY")

        col.separator()
        row = col.row(align=True)
        row.operator("ludo3d.mcp_gen_token", text="Token Baru", icon="KEYINGSET")
        row.operator("ludo3d.mcp_copy_url", text="Salin URL", icon="COPYDOWN")
        col.operator("ludo3d.mcp_test", text="Test Koneksi Lokal & Tunnel", icon="URL")
        _draw_report(self.layout, s.last_report)


class LUDO3D_PT_pawn(_Base, bpy.types.Panel):
    bl_label = "Pion / Karakter"
    bl_idname = "LUDO3D_PT_pawn"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)
        col.label(text="1. Normalisasi (pilih mesh)")
        col.prop(s, "pawn_target_height")
        col.prop(s, "pawn_rotate_z")
        col.operator("ludo3d.normalize_pawn", icon="OBJECT_ORIGIN")

        col.separator()
        col.label(text="2. Material tim (slot aktif)")
        row = col.row(align=True)
        for key, label in (("PRIMARY", "Primary"), ("ACCENT", "Accent"), ("GLOW", "Glow")):
            row.operator("ludo3d.assign_team_role", text=label).role = key

        col.separator()
        col.label(text="3. Anggaran poligon")
        col.prop(s, "pawn_target_tris")
        row = col.row(align=True)
        row.operator("ludo3d.budget_check", icon="CHECKMARK")
        row.operator("ludo3d.decimate_to_budget", icon="MOD_DECIM")

        col.separator()
        col.label(text="4. Export & Publish DLC")
        col.prop(s, "pawn_id")
        col.prop(s, "confirm_overwrite")
        col.operator("ludo3d.export_pawn", icon="EXPORT")
        col.operator("ludo3d.quick_export_publish", text="Export & Publish ke DLC (1-Klik)", icon="WORLD").kind = "pawn"

        _draw_report(self.layout, s.last_report)


class LUDO3D_PT_map(_Base, bpy.types.Panel):
    bl_label = "Papan 3D Ludo (Map)"
    bl_idname = "LUDO3D_PT_map"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)
        col.prop(s, "map_id")
        col.prop(s, "map_title")
        col.operator("ludo3d.load_ludo_board", icon="IMPORT")

        col.separator()
        col.label(text="Tema & Geometri")
        col.prop(s, "map_center_style")
        col.prop(s, "map_yard_deco")
        col.prop(s, "map_tile_style")
        col.prop(s, "map_elevation_style")
        if s.map_elevation_style != "flat":
            col.prop(s, "map_elevation_amp")
        col.prop(s, "map_yard_elevation")
        col.prop(s, "map_home_step_rise")

        col.separator()
        col.label(text="Palet Papan & Langit")
        row = col.row(align=True)
        row.prop(s, "map_frame_color", text="Frame")
        row.prop(s, "map_trim_color", text="Trim")
        row = col.row(align=True)
        row.prop(s, "map_tile_color", text="Ubin")
        row.prop(s, "map_tile_alt_color", text="Alt")
        row = col.row(align=True)
        row.prop(s, "map_center_color", text="Tengah")
        row.prop(s, "map_sky_top", text="Langit")
        col.prop(s, "map_sky_horizon", text="Horizon")

        col.separator()
        col.label(text="Warna 4 Tim")
        row = col.row(align=True)
        row.prop(s, "map_team_0", text="")
        row.prop(s, "map_team_1", text="")
        row.prop(s, "map_team_2", text="")
        row.prop(s, "map_team_3", text="")

        col.separator()
        col.label(text="Marker Prop (Empty)")
        row = col.row(align=True)
        row.operator("ludo3d.add_board_marker", text="+ Pulau", icon="EMPTY_AXIS").marker_type = "island"
        row.operator("ludo3d.add_board_marker", text="+ Ring", icon="MESH_TORUS").marker_type = "ring"
        row = col.row(align=True)
        row.operator("ludo3d.add_board_marker", text="+ Blok", icon="MESH_CUBE").marker_type = "block"
        row.operator("ludo3d.add_board_marker", text="+ Silinder", icon="MESH_CYLINDER").marker_type = "cylinder"
        row = col.row(align=True)
        row.operator("ludo3d.add_board_marker", text="+ Kerucut", icon="MESH_CONE").marker_type = "cone"
        row.operator("ludo3d.add_board_marker", text="+ Bola", icon="MESH_UVSPHERE").marker_type = "sphere"

        col.separator()
        col.prop(s, "confirm_overwrite")
        col.operator("ludo3d.export_ludo_board", icon="EXPORT")
        col.operator("ludo3d.quick_export_publish", text="Export & Publish ke DLC (1-Klik)", icon="WORLD").kind = "ludo"

        _draw_report(self.layout, s.last_report)


class LUDO3D_PT_dice(_Base, bpy.types.Panel):
    bl_label = "Master Template Dadu 3D"
    bl_idname = "LUDO3D_PT_dice"
    bl_parent_id = "LUDO3D_PT_main"

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)
        col.operator("ludo3d.create_dice_template", icon="MESH_CUBE")
        row = col.row(align=True)
        row.operator("ludo3d.apply_dice_image", text="Ganti Gambar", icon="IMAGE_DATA")
        row.operator("ludo3d.clear_dice_image", text="Mode Material", icon="MATERIAL")
        col.separator()
        col.prop(s, "dice_id")
        col.prop(s, "dice_title")
        col.prop(s, "dice_show_pips")
        col.separator()
        row2 = col.row(align=True)
        row2.operator("ludo3d.export_dice", text="Export Dadu", icon="EXPORT")
        row2.operator("ludo3d.publish_dice", text="Publish 1-Klik", icon="WORLD")

class LUDO3D_PT_dlc(_Base, bpy.types.Panel):
    bl_label = "Paket DLC & Publish"
    bl_idname = "LUDO3D_PT_dlc"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column(align=True)
        col.prop(s, "dlc_kind")
        col.prop(s, "dlc_id")
        col.prop(s, "dlc_title")
        col.prop(s, "dlc_description")
        col.prop(s, "dlc_version")
        col.operator("ludo3d.check_live_dlc", icon="FILE_REFRESH")

        col.separator()
        col.prop(s, "dlc_unlock_type")
        if s.dlc_unlock_type == "shop":
            col.prop(s, "dlc_cost_vp")
        col.prop(s, "dlc_qa_status")
        col.prop(s, "dlc_required")
        col.prop(s, "dlc_file_path")

        col.separator()
        col.operator("ludo3d.publish_via_studio", icon="WORLD")
        col.operator("ludo3d.build_dlc_package", icon="PACKAGE")

        col.separator()
        col.label(text="Opsional: Register Langsung (/api/dlc)")
        col.prop(s, "dlc_public_url")
        col.operator("ludo3d.publish_direct_dlc", icon="EXPORT")

        _draw_report(self.layout, s.last_report)


class LUDO3D_PT_project(_Base, bpy.types.Panel):
    bl_label = "Project"
    bl_idname = "LUDO3D_PT_project"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column()
        col.operator("ludo3d.check_project", icon="FILE_REFRESH")
        col.prop(s, "confirm_overwrite")


class LUDO3D_PT_studio_sync(_Base, bpy.types.Panel):
    bl_label = "3D Ludo Studio (Satu Pintu)"
    bl_idname = "LUDO3D_PT_studio_sync"
    bl_parent_id = "LUDO3D_PT_main"

    def draw(self, context):
        s = context.scene.ludo3d
        sc = context.scene
        col = self.layout.column(align=True)

        total_str = "%d Pion | %d Map | %d Dadu" % (
            len(sc.ludo3d_studio_pawns), len(sc.ludo3d_studio_maps), len(sc.ludo3d_studio_dice)
        )
        has_any = len(sc.ludo3d_studio_pawns) or len(sc.ludo3d_studio_maps) or len(sc.ludo3d_studio_dice)
        col.operator(
            "ludo3d.studio_pull_catalog",
            text=("Segarkan Studio (" + total_str + ")") if has_any else "Tarik Katalog dari Studio",
            icon="FILE_REFRESH",
        )

        col.separator()
        row = col.row(align=True)
        row.prop(s, "studio_tab", expand=True)

        if s.studio_tab == "PAWNS":
            col.template_list(
                "LUDO3D_UL_catalog_item", "studio_pawns",
                sc, "ludo3d_studio_pawns", s, "studio_pawn_index", rows=4,
            )
            col.operator("ludo3d.studio_pull_pawn", text="Tarik Pion ke Viewport", icon="MESH_MONKEY")
        elif s.studio_tab == "MAPS":
            col.template_list(
                "LUDO3D_UL_catalog_item", "studio_maps",
                sc, "ludo3d_studio_maps", s, "studio_map_index", rows=4,
            )
            col.operator("ludo3d.studio_pull_map", text="Tarik Map 1:1 ke Viewport", icon="WORLD")
        elif s.studio_tab == "DICE":
            col.template_list(
                "LUDO3D_UL_catalog_item", "studio_dice",
                sc, "ludo3d_studio_dice", s, "studio_dice_index", rows=4,
            )
            row_d = col.row(align=True)
            row_d.operator("ludo3d.studio_pull_dice", text="Tarik Dadu ke Viewport", icon="MESH_CUBE")
            row_d.operator("ludo3d.create_dice_template", text="Master Baru", icon="ADD")
        else:
            col.template_list(
                "LUDO3D_UL_catalog_item", "studio_prefabs",
                sc, "ludo3d_studio_prefabs", s, "studio_prefab_index", rows=4,
            )
            col.operator("ludo3d.studio_pull_prefab", text="Tarik Prefab ke Viewport", icon="OUTLINER_COLLECTION")

        col.separator()
        box = col.box()
        box.label(text="Kirim & Publish ke Game (via Studio)", icon="EXPORT")
        box.prop(s, "dlc_kind")
        box.prop(s, "dlc_id")
        box.prop(s, "dlc_title")
        box.prop(s, "studio_auto_publish")
        box.operator("ludo3d.studio_send", text="Kirim & Publish ke Game", icon="CHECKMARK")

        _draw_report(self.layout, s.studio_sync_report)
