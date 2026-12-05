import os

import bpy

from .. import preferences


class LUDO3D_OT_check_project(bpy.types.Operator):
    bl_idname = "ludo3d.check_project"
    bl_label = "Cek Project 3d-ludo"
    bl_description = "Pastikan folder project valid (ada project.godot, assets/pawns)"

    def execute(self, context):
        root = preferences.project_dir(context)
        if not os.path.isdir(root):
            self.report({"ERROR"}, "Folder tidak ada: %s" % root)
            return {"CANCELLED"}
        if not os.path.isfile(os.path.join(root, "project.godot")):
            self.report({"ERROR"}, "project.godot tidak ditemukan di %s" % root)
            return {"CANCELLED"}
        pawns = os.path.join(root, "assets", "pawns")
        n = len([f for f in os.listdir(pawns) if f.lower().endswith(".glb")]) if os.path.isdir(pawns) else 0
        self.report({"INFO"}, "Project OK: %d pion GLB di assets/pawns" % n)
        return {"FINISHED"}
