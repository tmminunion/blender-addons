"""Real Blender headless CI test for Ludo3D DLC Tools.

Jalankan di GitHub Actions atau lokal dengan Blender 4.2+:
    blender --background --factory-startup --python scripts/blender_ci_test.py -- exports/ludo3d_dlc_tools_v0.2.0_legacy.zip
"""
import os
import sys
import tempfile

import addon_utils
import bpy


def get_zip_arg():
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        if idx + 1 < len(sys.argv):
            return os.path.abspath(sys.argv[idx + 1])
    raise RuntimeError("Berikan path file ZIP addon setelah '--'")


def main():
    zip_path = get_zip_arg()
    print(f"[CI] Testing Blender {bpy.app.version_string} with {zip_path}")
    assert os.path.isfile(zip_path), f"ZIP tidak ditemukan: {zip_path}"

    # 1) Install & enable addon in real Blender
    bpy.ops.preferences.addon_install(filepath=zip_path, overwrite=True)
    mod_name = "ludo3d_dlc_tools"
    bpy.ops.preferences.addon_enable(module=mod_name)
    loaded_default, loaded_state = addon_utils.check(mod_name)
    assert loaded_state, f"Addon {mod_name} gagal diaktifkan di Blender"
    assert hasattr(bpy.context.scene, "ludo3d"), "Scene.ludo3d tidak terpasang"
    print("[CI OK] Addon terpasang & aktif di Blender asli!")

    with tempfile.TemporaryDirectory() as tmpdir:
        prefs = bpy.context.preferences.addons[mod_name].preferences
        prefs.export_dir = tmpdir

        # 2) Test Modul A (Pawn): buat mesh, normalisasi, assign material, budget check, export GLB
        bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2, location=(1.5, -0.8, 2.0))
        obj = bpy.context.active_object
        obj.select_set(True)
        mat = bpy.data.materials.new(name="TestMat")
        obj.data.materials.append(mat)
        obj.active_material_index = 0

        s = bpy.context.scene.ludo3d
        s.pawn_id = "ci_test_pion"
        s.pawn_target_height = 1.4
        s.confirm_overwrite = True

        res = bpy.ops.ludo3d.normalize_pawn()
        assert "FINISHED" in res, f"normalize_pawn gagal: {res}"
        res = bpy.ops.ludo3d.assign_team_role(role="PRIMARY")
        assert "FINISHED" in res, f"assign_team_role gagal: {res}"
        assert "TeamPrimary" in obj.active_material.name, f"Material belum di-rename: {obj.active_material.name}"
        res = bpy.ops.ludo3d.budget_check()
        assert "FINISHED" in res, f"budget_check gagal: {res}"
        res = bpy.ops.ludo3d.export_pawn()
        assert "FINISHED" in res, f"export_pawn gagal: {res}"

        out_glb = os.path.join(tmpdir, "pawns", "ci_test_pion.glb")
        assert os.path.isfile(out_glb) and os.path.getsize(out_glb) > 100, f"GLB hasil export tidak ditemukan: {out_glb}"
        print(f"[CI OK] Modul Pion: export GLB sukses ({os.path.getsize(out_glb)} bytes)")

        # 3) Test Modul B (Map / Papan Ludo): tambah marker & export JSON
        s.map_id = "ci_test_papan"
        s.map_title = "CI Test Papan"
        res = bpy.ops.ludo3d.add_board_marker(marker_type="island")
        assert "FINISHED" in res, f"add_board_marker gagal: {res}"
        res = bpy.ops.ludo3d.export_ludo_board()
        assert "FINISHED" in res, f"export_ludo_board gagal: {res}"

        out_json = os.path.join(tmpdir, "ludo", "ci_test_papan.json")
        assert os.path.isfile(out_json) and os.path.getsize(out_json) > 50, f"JSON papan tidak ditemukan: {out_json}"
        print(f"[CI OK] Modul Map Ludo: export JSON sukses ({os.path.getsize(out_json)} bytes)")

        # 4) Test Modul C (DLC Packager): buat paket ZIP + manifest.json
        res = bpy.ops.ludo3d.build_dlc_package()
        assert "FINISHED" in res, f"build_dlc_package gagal: {res}"
        out_zip = os.path.join(tmpdir, "dlc", "ci_test_papan_v1.zip")
        assert os.path.isfile(out_zip) and os.path.getsize(out_zip) > 100, f"ZIP DLC tidak ditemukan: {out_zip}"
        print(f"[CI OK] Modul DLC Packager: ZIP + manifest sukses ({os.path.getsize(out_zip)} bytes)")

    # 5) Disable cleanly
    bpy.ops.preferences.addon_disable(module=mod_name)
    print("[CI OK] SEMUA PENGUJIAN BLENDER ASLI LOLOS!")


if __name__ == "__main__":
    main()
