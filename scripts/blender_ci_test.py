"""Real Blender headless CI test for Ludo3D DLC Tools (including HTTP MCP Server).

Jalankan di GitHub Actions atau lokal dengan Blender 4.2+:
    blender --background --factory-startup --python scripts/blender_ci_test.py -- exports/ludo3d_dlc_tools_v0.3.0_legacy.zip
"""
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request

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
    _, loaded_state = addon_utils.check(mod_name)
    assert loaded_state, f"Addon {mod_name} gagal diaktifkan di Blender"
    assert hasattr(bpy.context.scene, "ludo3d"), "Scene.ludo3d tidak terpasang"
    print("[CI OK] Addon terpasang & aktif di Blender asli!")

    with tempfile.TemporaryDirectory() as tmpdir:
        prefs = bpy.context.preferences.addons[mod_name].preferences
        prefs.export_dir = tmpdir

        # 2) Test Modul A (Pawn)
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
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

        assert "FINISHED" in bpy.ops.ludo3d.normalize_pawn()
        assert "FINISHED" in bpy.ops.ludo3d.assign_team_role(role="PRIMARY")
        assert "TeamPrimary" in obj.active_material.name
        assert "FINISHED" in bpy.ops.ludo3d.budget_check()
        assert "FINISHED" in bpy.ops.ludo3d.export_pawn()

        out_glb = os.path.join(tmpdir, "pawns", "ci_test_pion.glb")
        assert os.path.isfile(out_glb) and os.path.getsize(out_glb) > 100
        print(f"[CI OK] Modul Pion: export GLB sukses ({os.path.getsize(out_glb)} bytes)")

        # 3) Test Modul B (Map / Papan Ludo)
        s.map_id = "ci_test_papan"
        s.map_title = "CI Test Papan"
        assert "FINISHED" in bpy.ops.ludo3d.add_board_marker(marker_type="island")
        assert "FINISHED" in bpy.ops.ludo3d.export_ludo_board()

        out_json = os.path.join(tmpdir, "ludo", "ci_test_papan.json")
        assert os.path.isfile(out_json) and os.path.getsize(out_json) > 50
        print(f"[CI OK] Modul Map Ludo: export JSON sukses ({os.path.getsize(out_json)} bytes)")

        # 4) Test Modul C (DLC Packager)
        assert "FINISHED" in bpy.ops.ludo3d.build_dlc_package()
        out_zip = os.path.join(tmpdir, "dlc", "ci_test_papan_v1.zip")
        assert os.path.isfile(out_zip) and os.path.getsize(out_zip) > 100
        print(f"[CI OK] Modul DLC Packager: ZIP + manifest sukses ({os.path.getsize(out_zip)} bytes)")

        # 5) Test Built-in HTTP MCP Server
        prefs.mcp_port = 19876
        prefs.mcp_token = "ci_secret_tok_123"
        assert "FINISHED" in bpy.ops.ludo3d.mcp_start()
        try:
            # 5a) GET /health
            with urllib.request.urlopen("http://127.0.0.1:19876/health", timeout=5) as r:
                hd = json.loads(r.read().decode("utf-8"))
                assert hd.get("ok") is True and hd.get("mcp") == "ludo3d-blender-mcp"

            # 5b) Unauthorized POST must return 401
            bad_req = urllib.request.Request(
                "http://127.0.0.1:19876/mcp",
                data=b'{"jsonrpc":"2.0","id":1,"method":"ping"}',
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            try:
                urllib.request.urlopen(bad_req, timeout=5)
                raise AssertionError("Seharusnya 401 tanpa token")
            except urllib.error.HTTPError as e:
                assert e.code == 401

            # 5c) Authorized initialize + tools/list via /t/<token>/mcp
            mcp_url = "http://127.0.0.1:19876/t/ci_secret_tok_123/mcp"
            for method in ("initialize", "tools/list"):
                req = urllib.request.Request(
                    mcp_url,
                    data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    res = json.loads(r.read().decode("utf-8"))
                    assert "result" in res, f"MCP {method} gagal: {res}"
                    if method == "tools/list":
                        assert len(res["result"]["tools"]) == 7

            # 5d) Authorized tools/call (blender_scene_info) — pump main-thread queue in headless mode
            import ludo3d_dlc_tools.mcp_server as m_srv
            call_box = {}

            def do_call():
                req = urllib.request.Request(
                    mcp_url,
                    data=json.dumps({
                        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                        "params": {"name": "blender_scene_info", "arguments": {}},
                    }).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=10) as r:
                    call_box["resp"] = json.loads(r.read().decode("utf-8"))

            t = threading.Thread(target=do_call)
            t.start()
            while t.is_alive():
                m_srv.RUNTIME._poll_timer()
                t.join(timeout=0.05)
            assert "resp" in call_box and not call_box["resp"]["result"].get("isError"), call_box
            print("[CI OK] HTTP MCP Server: /health, 401 guard, initialize, tools/list (7 tools) & tools/call lolos!")
        finally:
            bpy.ops.ludo3d.mcp_stop()

    bpy.ops.preferences.addon_disable(module=mod_name)
    print("[CI OK] SEMUA PENGUJIAN BLENDER ASLI (v0.3.0 + MCP) LOLOS!")


if __name__ == "__main__":
    main()
