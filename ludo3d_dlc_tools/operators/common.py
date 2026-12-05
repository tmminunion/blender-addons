"""Helper operator (butuh bpy). Hitungan murni ada di utils/."""
import os

import bpy

from ..utils import glb_checks, pawn_math

LEVEL_ICON = {"OK": "CHECKMARK", "WARN": "ERROR", "FAIL": "CANCEL", "INFO": "INFO"}


def selected_meshes(context):
    return [o for o in context.selected_objects if o.type == "MESH"]


def rigged_error(objs):
    for o in objs:
        if any(m.type == "ARMATURE" for m in o.modifiers):
            return "'%s' memakai Armature (rig). Fase 3 hanya mendukung pion statis." % o.name
    return ""


def world_bbox(objs, depsgraph):
    """bbox dunia (Blender, Z atas) dari mesh ter-evaluasi (modifier ikut dihitung)."""
    import mathutils
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    for o in objs:
        eo = o.evaluated_get(depsgraph)
        for c in eo.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for a in range(3):
                lo[a] = min(lo[a], w[a])
                hi[a] = max(hi[a], w[a])
    return tuple(lo), tuple(hi)


def count_tris_and_materials(objs, depsgraph):
    tris = 0
    used = []
    for o in objs:
        eo = o.evaluated_get(depsgraph)
        me = eo.to_mesh()
        try:
            slots = eo.material_slots
            for p in me.polygons:
                tris += max(len(p.vertices) - 2, 0)
                if p.material_index < len(slots):
                    m = slots[p.material_index].material
                    if m and m.name not in used:
                        used.append(m.name)
        finally:
            eo.to_mesh_clear()
    return tris, used


def build_info(objs, depsgraph):
    """Dict seperti glb_checks.analyze(), dalam ruang glTF, dari objek terpilih."""
    bmin, bmax = world_bbox(objs, depsgraph)
    gmin, gmax = pawn_math.blender_bbox_to_gltf(bmin, bmax)
    tris, mats = count_tris_and_materials(objs, depsgraph)
    return {
        "tris": tris, "bbox_min": list(gmin), "bbox_max": list(gmax),
        "height": gmax[1] - gmin[1], "materials": mats,
        "file_size": None, "extensions_required": [],
    }


def store_report(context, results):
    context.scene.ludo3d.last_report = "\n".join("%s|%s" % (lvl, msg) for lvl, msg in results)


def worst(results):
    lv = {r[0] for r in results}
    return "FAIL" if "FAIL" in lv else "WARN" if "WARN" in lv else "OK"


def export_root(context):
    from .. import preferences
    p = preferences.get_prefs(context)
    raw = p.export_dir if p else "//ludo3d_exports/"
    if raw.startswith("//") and not bpy.data.filepath:
        return os.path.expanduser("~/ludo3d_exports")  # .blend belum disimpan
    return os.path.abspath(bpy.path.abspath(raw))
