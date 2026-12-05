"""Uji di dalam Blender asli (dijalankan oleh scripts/ci_blender.sh setelah addon dipasang
sebagai Extension). Membuat pion sintetis lalu menjalankan semua operator Fase 3.

  blender --background --python-exit-code 1 --python tests/blender_ci_test.py
"""
import importlib
import math
import os
import struct
import sys
import tempfile
import traceback

import addon_utils
import bpy
import mathutils

failures = []


def check(name, cond, detail=""):
    print(("[ OK ] " if cond else "[FAIL] ") + name + (("  -> " + str(detail)) if detail and not cond else ""))
    if not cond:
        failures.append(name)


def expect_error(name, fn):
    try:
        fn()
    except RuntimeError as e:
        check(name, True)
        return str(e)
    check(name, False, "tidak ada error")
    return ""


def find_module():
    names = [k for k in bpy.context.preferences.addons.keys() if k.endswith("ludo3d_dlc_tools")]
    if not names:
        cand = [m.__name__ for m in addon_utils.modules() if m.__name__.endswith("ludo3d_dlc_tools")]
        if cand:
            addon_utils.enable(cand[0], default_set=False, persistent=False)
            names = cand
    return names[0] if names else None


def bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for o in objs:
        for c in o.evaluated_get(dg).bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for a in range(3):
                lo[a] = min(lo[a], w[a])
                hi[a] = max(hi[a], w[a])
    return lo, hi


def tris(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in objs:
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        n += sum(len(p.vertices) - 2 for p in me.polygons)
        eo.to_mesh_clear()
    return n


def select(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def main():
    print("Blender", bpy.app.version_string)
    name = find_module()
    check("extension terpasang & aktif", name is not None, list(bpy.context.preferences.addons.keys()))
    if not name:
        return
    print("modul:", name)
    check("Scene.ludo3d terdaftar", hasattr(bpy.types.Scene, "ludo3d"))
    for op in ("check_project", "normalize_pawn", "assign_team_role", "budget_check",
               "decimate_to_budget", "export_pawn"):
        check("operator ludo3d.%s ada" % op, hasattr(bpy.ops.ludo3d, op))
    prefs = bpy.context.preferences.addons[name].preferences
    check("preferences addon tersedia", prefs is not None and hasattr(prefs, "project_path"))
    if not hasattr(bpy.ops.export_scene, "gltf"):
        addon_utils.enable("io_scene_gltf2", default_set=False, persistent=False)
    glb_checks = importlib.import_module(name + ".utils.glb_checks")

    tmp = tempfile.mkdtemp(prefix="ludo3d_ci_")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tmp, "ci.blend"))

    # --- scene pion sintetis: badan (tinggi 4, jauh dari origin) + kepala sebagai anak
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0, location=(3, -2, 7))
    body = bpy.context.active_object
    body.name = "Body"
    body.scale = (0.8, 0.8, 2.0)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.5, location=(3, -2, 10))
    head = bpy.context.active_object
    head.name = "Head"
    head.parent = body
    head.matrix_parent_inverse = body.matrix_world.inverted()
    for o, mname in ((body, "Armor"), (head, "Skin")):
        m = bpy.data.materials.new(mname)
        o.data.materials.append(m)
    t0 = tris([body, head])
    check("scene sintetis dibuat (>1000 tris)", t0 > 1000, t0)

    s = bpy.context.scene.ludo3d
    s.pawn_target_height = 1.4
    s.pawn_id = "ci_test_pawn"

    # --- normalisasi
    select([body, head], body)
    bpy.ops.ludo3d.normalize_pawn()
    lo, hi = bbox([body, head])
    check("normalisasi: tinggi 1.4", abs((hi[2] - lo[2]) - 1.4) < 0.01, hi[2] - lo[2])
    check("normalisasi: dasar z=0", abs(lo[2]) < 0.01, lo[2])
    check("normalisasi: terpusat x,y", abs((lo[0] + hi[0]) / 2) < 0.01 and abs((lo[1] + hi[1]) / 2) < 0.01)
    check("normalisasi: parent dilepas", body.parent is None and head.parent is None)
    check("normalisasi: skala di-apply", all(abs(v - 1) < 1e-4 for v in head.scale) and all(abs(v - 1) < 1e-4 for v in body.scale))

    # --- peran material
    select([body, head], body)
    body.active_material_index = 0
    bpy.ops.ludo3d.assign_team_role(role="PRIMARY")
    check("slot badan -> TeamPrimary", body.material_slots[0].material.name == "TeamPrimary")
    select([body, head], head)
    bpy.ops.ludo3d.assign_team_role(role="ACCENT")
    check("slot kepala -> TeamAccent", head.material_slots[0].material.name == "TeamAccent")

    # --- budget check
    select([body, head], body)
    bpy.ops.ludo3d.budget_check()
    rep = s.last_report
    check("budget check mengisi laporan", "tris" in rep and "|" in rep, rep)
    check("budget check: material tim terdeteksi", "material tim" in rep, rep)

    # --- decimate
    s.pawn_target_tris = 300
    bpy.ops.ludo3d.decimate_to_budget()
    t1 = tris([body, head])
    check("decimate: tris turun jauh (<= 450)", t1 <= 450, "%d -> %d" % (t0, t1))

    # --- export + validasi hasil
    select([body, head], body)
    s.confirm_overwrite = False
    bpy.ops.ludo3d.export_pawn()
    out = os.path.join(tmp, "ludo3d_exports", "pawns", "ci_test_pawn.glb")
    check("export: file GLB ada", os.path.isfile(out), out)
    if os.path.isfile(out):
        with open(out, "rb") as f:
            check("export: magic glTF", f.read(4) == b"glTF")
        _info, res = glb_checks.check_pawn(out)
        check("export: validator tanpa FAIL", all(l != "FAIL" for l, _ in res), res)
        check("export: material tim ikut", any("material tim" in m and l == "OK" for l, m in res), res)
        check("export: tinggi ~1.4 (ruang glTF)", _info["height"] is not None and abs(_info["height"] - 1.4) < 0.15, _info["height"])
    expect_error("export ulang tanpa izin timpa ditolak", lambda: bpy.ops.ludo3d.export_pawn())
    s.confirm_overwrite = True
    bpy.ops.ludo3d.export_pawn()
    check("export dengan izin timpa berhasil", os.path.isfile(out))
    s.pawn_id = "Bad Id!"
    expect_error("id pion tidak valid ditolak", lambda: bpy.ops.ludo3d.export_pawn())

    # --- cek project
    proj = os.path.join(tmp, "proj")
    os.makedirs(proj)
    prefs.project_path = proj
    expect_error("check_project tanpa project.godot ditolak", lambda: bpy.ops.ludo3d.check_project())
    open(os.path.join(proj, "project.godot"), "w").close()
    r = bpy.ops.ludo3d.check_project()
    check("check_project dengan project.godot OK", r == {"FINISHED"}, r)

    # --- matikan addon bersih
    addon_utils.disable(name, default_set=False)
    check("disable: Scene.ludo3d terhapus", not hasattr(bpy.types.Scene, "ludo3d"))


try:
    main()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    failures.append("exception tak tertangani")

print("\n%s" % ("SEMUA LOLOS" if not failures else "GAGAL (%d): %s" % (len(failures), "; ".join(failures))))
sys.exit(1 if failures else 0)
