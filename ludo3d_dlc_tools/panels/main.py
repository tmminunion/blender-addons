import os

import bpy

from .. import preferences
from ..operators.common import LEVEL_ICON


class _Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ludo3D"


class LUDO3D_PT_main(_Base, bpy.types.Panel):
    bl_label = "Ludo3D DLC Tools"
    bl_idname = "LUDO3D_PT_main"

    def draw(self, context):
        col = self.layout.column(align=True)
        root = preferences.project_dir(context)
        ok = os.path.isfile(os.path.join(root, "project.godot"))
        col.label(text="Project: " + (os.path.basename(root) or root), icon="CHECKMARK" if ok else "ERROR")
        col.label(text="Buka sub-panel di bawah.")


class LUDO3D_PT_pawn(_Base, bpy.types.Panel):
    bl_label = "Pion / Karakter"
    bl_idname = "LUDO3D_PT_pawn"
    bl_parent_id = "LUDO3D_PT_main"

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
        col.label(text="4. Export GLB")
        col.prop(s, "pawn_id")
        col.prop(s, "confirm_overwrite")
        col.operator("ludo3d.export_pawn", icon="EXPORT")

        if s.last_report:
            box = self.layout.box()
            box.label(text="Laporan terakhir")
            for line in s.last_report.split("\n"):
                lvl, _, msg = line.partition("|")
                box.label(text=msg, icon=LEVEL_ICON.get(lvl, "DOT"))


class LUDO3D_PT_map(_Base, bpy.types.Panel):
    bl_label = "Map"
    bl_idname = "LUDO3D_PT_map"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column()
        col.prop(s, "map_id")
        col.label(text="Map = JSON prosedural (bukan GLB)", icon="INFO")
        col.label(text="Editor palet/base/prop: Fase 4", icon="TIME")


class LUDO3D_PT_dlc(_Base, bpy.types.Panel):
    bl_label = "Paket DLC"
    bl_idname = "LUDO3D_PT_dlc"
    bl_parent_id = "LUDO3D_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.ludo3d
        col = self.layout.column()
        col.prop(s, "dlc_kind")
        col.prop(s, "dlc_id")
        col.prop(s, "dlc_title")
        col.prop(s, "dlc_version")
        col.label(text="Manifest + sha256 + zip: Fase 5", icon="TIME")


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
        col.label(text="Copy to Project: Fase 6", icon="TIME")
