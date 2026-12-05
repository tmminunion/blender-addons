import os

import bpy

from .. import preferences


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
        col = self.layout.column()
        col.prop(s, "pawn_id")
        box = col.box()
        box.label(text="Standar game:", icon="INFO")
        box.label(text="Pivot di kaki (y=0), model terpusat")
        box.label(text="< 4000 tris, < 300 KB")
        box.label(text="Material: TeamPrimary (+Accent/Glow)")
        col.label(text="Tombol aksi: Fase 3", icon="TIME")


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
