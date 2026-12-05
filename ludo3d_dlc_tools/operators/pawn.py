"""Operator Modul A: Pion / Karakter (butuh Blender)."""
import math
import os

import bpy
from bpy.props import EnumProperty

from ..utils import glb_checks, naming, pawn_math
from . import common

ROLE_ITEMS = [
    ("PRIMARY", "Primary", "Warna tim utama (TeamPrimary)"),
    ("ACCENT", "Accent", "Warna tim lebih gelap (TeamAccent)"),
    ("GLOW", "Glow", "Warna tim menyala (TeamGlow)"),
]
ROLE_NAMES = {"PRIMARY": "TeamPrimary", "ACCENT": "TeamAccent", "GLOW": "TeamGlow"}
ROLE_COLORS = {"PRIMARY": (0.20, 0.45, 1.0, 1.0), "ACCENT": (0.10, 0.25, 0.60, 1.0), "GLOW": (0.50, 0.80, 1.0, 1.0)}


def _mesh_poll(cls, context):
    return context.mode == "OBJECT" and any(o.type == "MESH" for o in context.selected_objects)


class LUDO3D_OT_normalize_pawn(bpy.types.Operator):
    bl_idname = "ludo3d.normalize_pawn"
    bl_label = "Normalisasi Pion"
    bl_description = ("Skala ke tinggi target, dasar di z=0, terpusat di origin, lalu apply transform. "
                      "Objek terpilih dilepas dari parent (posisi dunia dipertahankan)")
    bl_options = {"REGISTER", "UNDO"}

    poll = classmethod(_mesh_poll)

    def execute(self, context):
        import mathutils
        s = context.scene.ludo3d
        objs = common.selected_meshes(context)
        err = common.rigged_error(objs)
        if err:
            self.report({"ERROR"}, err)
            return {"CANCELLED"}

        dg = context.evaluated_depsgraph_get()
        bmin, bmax = common.world_bbox(objs, dg)
        try:
            scale, c = pawn_math.compute_normalize(bmin, bmax, s.pawn_target_height)
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}

        for o in objs:                       # lepas parent, pertahankan posisi dunia
            if o.parent is not None:
                mw = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = mw
            if o.data.users > 1:             # transform_apply gagal pada data multi-user
                o.data = o.data.copy()

        M = (mathutils.Matrix.Rotation(math.radians(s.pawn_rotate_z), 4, "Z")
             @ mathutils.Matrix.Scale(scale, 4)
             @ mathutils.Matrix.Translation(-mathutils.Vector(c)))
        for o in objs:
            o.matrix_world = M @ o.matrix_world
        context.view_layer.update()

        with context.temp_override(active_object=objs[0], object=objs[0],
                                   selected_editable_objects=objs):
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        bmin2, bmax2 = common.world_bbox(objs, context.evaluated_depsgraph_get())
        self.report({"INFO"}, "Dinormalisasi: skala x%.3f, tinggi %.2f, dasar z=%.3f"
                    % (scale, bmax2[2] - bmin2[2], bmin2[2]))
        return {"FINISHED"}


class LUDO3D_OT_assign_team_role(bpy.types.Operator):
    bl_idname = "ludo3d.assign_team_role"
    bl_label = "Set Peran Material"
    bl_description = ("Jadikan slot material aktif sebagai TeamPrimary/TeamAccent/TeamGlow "
                      "(game mewarnai material ini sesuai warna tim)")
    bl_options = {"REGISTER", "UNDO"}

    role: EnumProperty(name="Peran", items=ROLE_ITEMS, default="PRIMARY")

    @classmethod
    def poll(cls, context):
        o = context.object
        return o is not None and o.type == "MESH" and len(o.material_slots) > 0

    def execute(self, context):
        obj = context.object
        slot = obj.material_slots[obj.active_material_index]
        name = ROLE_NAMES[self.role]
        target = bpy.data.materials.get(name)
        if target is None:
            cur = slot.material
            if cur is not None and cur.users == 1:
                cur.name = name                  # ganti nama saja, tampilan tetap
                target = cur
            else:
                target = cur.copy() if cur is not None else bpy.data.materials.new(name)
                target.name = name
            if cur is None:                      # material baru: beri warna petunjuk
                col = ROLE_COLORS[self.role]
                target.diffuse_color = col
                target.use_nodes = True
                bsdf = target.node_tree.nodes.get("Principled BSDF")
                if bsdf is not None:
                    bsdf.inputs["Base Color"].default_value = col
        slot.material = target
        self.report({"INFO"}, "Slot %d -> %s" % (obj.active_material_index + 1, target.name))
        return {"FINISHED"}


class LUDO3D_OT_budget_check(bpy.types.Operator):
    bl_idname = "ludo3d.budget_check"
    bl_label = "Cek Anggaran Pion"
    bl_description = "Hitung tris, tinggi, pivot, dan material objek terpilih terhadap standar game"
    bl_options = {"REGISTER"}

    poll = classmethod(_mesh_poll)

    def execute(self, context):
        objs = common.selected_meshes(context)
        info = common.build_info(objs, context.evaluated_depsgraph_get())
        res = glb_checks.check_info(info)
        common.store_report(context, res)
        lvl = common.worst(res)
        self.report({"ERROR"} if lvl == "FAIL" else {"WARNING"} if lvl == "WARN" else {"INFO"},
                    "Cek pion: %s (%d tris)" % (lvl, info["tris"]))
        return {"FINISHED"}


class LUDO3D_OT_decimate_to_budget(bpy.types.Operator):
    bl_idname = "ludo3d.decimate_to_budget"
    bl_label = "Decimate ke Target"
    bl_description = "Kurangi poligon objek terpilih (Decimate collapse, di-apply) sampai di bawah target tris"
    bl_options = {"REGISTER", "UNDO"}

    poll = classmethod(_mesh_poll)

    def execute(self, context):
        s = context.scene.ludo3d
        objs = common.selected_meshes(context)
        err = common.rigged_error(objs)
        if err:
            self.report({"ERROR"}, err)
            return {"CANCELLED"}
        for o in objs:
            if o.data.users > 1:
                o.data = o.data.copy()
            if o.data.shape_keys:
                self.report({"ERROR"}, "'%s' punya shape key; Decimate tidak bisa di-apply." % o.name)
                return {"CANCELLED"}

        tris = 0
        for _ in range(3):                         # rasio collapse hanya perkiraan; ulangi bila perlu
            tris, _m = common.count_tris_and_materials(objs, context.evaluated_depsgraph_get())
            if tris <= s.pawn_target_tris:
                break
            ratio = pawn_math.decimate_ratio(tris, s.pawn_target_tris)
            for o in objs:
                mod = o.modifiers.new("LudoDecimate", "DECIMATE")
                mod.decimate_type = "COLLAPSE"
                mod.ratio = ratio
                with context.temp_override(object=o, active_object=o):
                    bpy.ops.object.modifier_apply(modifier=mod.name)
            context.view_layer.update()
        tris, _m = common.count_tris_and_materials(objs, context.evaluated_depsgraph_get())
        ok = tris <= s.pawn_target_tris
        self.report({"INFO"} if ok else {"WARNING"},
                    "Sekarang %d tris (target %d)%s" % (tris, s.pawn_target_tris, "" if ok else " - belum tercapai, ulangi atau rapikan manual"))
        return {"FINISHED"}


class LUDO3D_OT_export_pawn(bpy.types.Operator):
    bl_idname = "ludo3d.export_pawn"
    bl_label = "Export Pion GLB"
    bl_description = "Export objek terpilih ke <folder export>/pawns/<id>.glb lalu validasi hasilnya"
    bl_options = {"REGISTER"}

    poll = classmethod(_mesh_poll)

    def execute(self, context):
        s = context.scene.ludo3d
        pid = s.pawn_id.strip()
        if not naming.is_valid_id(pid):
            hint = naming.sanitize_id(pid)
            self.report({"ERROR"}, "ID pion tidak valid (a-z, 0-9, _)%s"
                        % (" - usul: '%s'" % hint if hint else ""))
            return {"CANCELLED"}
        out_dir = os.path.join(common.export_root(context), "pawns")
        path = os.path.join(out_dir, pid + ".glb")
        if os.path.exists(path) and not s.confirm_overwrite:
            self.report({"ERROR"}, "File sudah ada: %s (centang 'Izinkan timpa file')" % path)
            return {"CANCELLED"}
        try:
            os.makedirs(out_dir, exist_ok=True)
            bpy.ops.export_scene.gltf(
                filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                export_yup=True, export_cameras=False, export_lights=False,
                export_draco_mesh_compression_enable=False)
        except Exception as e:  # noqa: BLE001 - tampilkan apa pun penyebabnya ke pengguna
            self.report({"ERROR"}, "Export gagal: %s" % e)
            return {"CANCELLED"}
        _info, res = glb_checks.check_pawn(path)
        common.store_report(context, res)
        lvl = common.worst(res)
        self.report({"ERROR"} if lvl == "FAIL" else {"WARNING"} if lvl == "WARN" else {"INFO"},
                    "Export %s: %s -> %s" % (lvl, pid, path))
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_normalize_pawn,
    LUDO3D_OT_assign_team_role,
    LUDO3D_OT_budget_check,
    LUDO3D_OT_decimate_to_budget,
    LUDO3D_OT_export_pawn,
)
