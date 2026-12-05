"""mcp_server.py — Streamable HTTP MCP Server langsung di dalam Blender.

Dirancang agar tinggal di-tunnel lewat Cloudflare Tunnel desktop (`http://127.0.0.1:9876`
atau `http://localhost:9876` — otomatis mendengarkan IPv4 127.0.0.1 dan IPv6 ::1).
Semua panggilan `bpy` dijalankan aman di main thread melalui `bpy.app.timers` + queue.
"""
import base64
import contextlib
import io
import json
import os
import queue
import secrets
import socket
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import bpy

from . import preferences
from .operators import common
from .operators import dice as op_dice
from .utils import dlc_client, mcp_protocol, naming


class _ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class _ReusableHTTPServerV6(_ReusableHTTPServer):
    address_family = socket.AF_INET6


class _BlenderMcpRuntime:
    def __init__(self):
        self.httpds = []
        self.threads = []
        self.port = 9876
        self.token = ""
        self.session_id = ""
        self.queue = queue.Queue()
        self.running = False

    def is_running(self):
        return self.running and bool(self.httpds)

    def dispatch_on_main_thread(self, fn, timeout=60.0):
        """Antrekan eksekusi fn() ke main thread Blender (atau langsung jika headless test)."""
        if threading.current_thread() is threading.main_thread():
            return fn()
        ev = threading.Event()
        box = {"ok": False, "value": None, "error": None}
        self.queue.put((fn, ev, box))
        if not ev.wait(timeout):
            raise TimeoutError("Blender main thread tidak merespons dalam %.0f detik" % timeout)
        if not box["ok"]:
            raise box["error"]
        return box["value"]

    def _poll_timer(self):
        if not self.running:
            return None  # hentikan timer
        processed = 0
        while processed < 8:
            try:
                fn, ev, box = self.queue.get_nowait()
            except queue.Empty:
                break
            try:
                box["value"] = fn()
                box["ok"] = True
            except Exception as exc:
                box["error"] = exc
                box["ok"] = False
            finally:
                ev.set()
            processed += 1
        return 0.05  # cek ulang tiap 50ms

    def start(self, port=9876, token=""):
        if self.is_running():
            return False, "MCP Server sudah berjalan di port %d" % self.port
        self.port = int(port)
        self.token = str(token or "").strip()
        self.session_id = secrets.token_hex(12)

        runtime = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):
                pass  # jangan banjiri console Blender

            def _send(self, status, payload=None, ctype="application/json; charset=utf-8", extra_headers=None):
                raw = b"" if payload is None else (
                    payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
                )
                self.send_response(status)
                if raw or status == 200:
                    self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Authorization, Mcp-Session-Id, MCP-Protocol-Version")
                self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
                if extra_headers:
                    for hk, hv in extra_headers.items():
                        self.send_header(hk, hv)
                self.end_headers()
                if raw:
                    self.wfile.write(raw)

            def do_OPTIONS(self):
                self._send(204, None)

            def do_DELETE(self):
                if not mcp_protocol.check_auth(self.path, self.headers, runtime.token):
                    self._send(401, {"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Unauthorized"}})
                    return
                self._send(200, {"ok": True})

            def do_GET(self):
                clean = self.path.split("?", 1)[0].rstrip("/")
                if clean in ("", "/health"):
                    self._send(200, {
                        "ok": True,
                        "mcp": "ludo3d-blender-mcp",
                        "version": mcp_protocol.SERVER_INFO["version"],
                        "blender": bpy.app.version_string,
                        "auth_required": bool(runtime.token),
                    })
                    return
                # Sesuai spesifikasi Streamable HTTP MCP 2025-03-26:
                # Server yang tidak membuka SSE stream unsolicited via GET wajib balas 405 Method Not Allowed.
                if clean == "/mcp" or clean.endswith("/mcp"):
                    if not mcp_protocol.check_auth(self.path, self.headers, runtime.token):
                        self._send(401, {"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Unauthorized"}})
                        return
                    self._send(405, {"ok": False, "error": "Gunakan POST untuk MCP Streamable HTTP"}, extra_headers={"Allow": "POST, DELETE, OPTIONS"})
                    return
                self._send(404, {"ok": False, "error": "Gunakan POST /mcp atau /t/<token>/mcp"})

            def do_POST(self):
                if not mcp_protocol.check_auth(self.path, self.headers, runtime.token):
                    self._send(401, {"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Unauthorized"}})
                    return

                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length > 0 else b""
                try:
                    req_obj = json.loads(raw.decode("utf-8"))
                except Exception as exc:
                    self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}})
                    return

                def exec_tool(name, args):
                    return runtime.dispatch_on_main_thread(lambda: _execute_blender_tool(name, args))

                resp = mcp_protocol.handle_jsonrpc(req_obj, exec_tool)
                hdrs = {"Mcp-Session-Id": runtime.session_id}
                if resp is None:
                    self._send(202, None, extra_headers=hdrs)
                    return

                # Jika client HANYA menerima text/event-stream (tanpa application/json), bungkus dalam SSE frame
                accept = str(self.headers.get("Accept") or "").lower()
                if "text/event-stream" in accept and "application/json" not in accept and "*/*" not in accept:
                    sse_body = ("event: message\ndata: " + json.dumps(resp, ensure_ascii=False) + "\n\n").encode("utf-8")
                    self._send(200, sse_body, ctype="text/event-stream; charset=utf-8", extra_headers=hdrs)
                else:
                    self._send(200, resp, extra_headers=hdrs)

        self.httpds = []
        self.threads = []
        # 1) Bind IPv4 127.0.0.1 (wajib)
        srv4 = _ReusableHTTPServer(("127.0.0.1", self.port), Handler)
        self.httpds.append(srv4)
        # 2) Bind IPv6 ::1 (opsional — agar Cloudflare Tunnel ke `http://localhost:9876` di Windows juga langsung tembus!)
        try:
            srv6 = _ReusableHTTPServerV6(("::1", self.port), Handler)
            self.httpds.append(srv6)
        except OSError:
            pass

        self.running = True
        for i, srv in enumerate(self.httpds):
            th = threading.Thread(target=srv.serve_forever, daemon=True, name="Ludo3DMcpHTTP_%d" % i)
            th.start()
            self.threads.append(th)

        if not bpy.app.timers.is_registered(self._poll_timer):
            bpy.app.timers.register(self._poll_timer, first_interval=0.05, persistent=True)
        return True, "MCP Server aktif di 127.0.0.1:%d (+IPv6)" % self.port if len(self.httpds) > 1 else "MCP Server aktif di http://127.0.0.1:%d" % self.port

    def stop(self):
        self.running = False
        for srv in self.httpds:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        self.httpds = []
        self.threads = []
        if bpy.app.timers.is_registered(self._poll_timer):
            try:
                bpy.app.timers.unregister(self._poll_timer)
            except Exception:
                pass
        return True, "MCP Server dihentikan"


RUNTIME = _BlenderMcpRuntime()


def _execute_blender_tool(name, args):
    ctx = bpy.context
    s = ctx.scene.ludo3d

    if name == "blender_scene_info":
        objs = [
            {
                "name": o.name,
                "type": o.type,
                "selected": o.select_get(),
                "location": [round(v, 3) for v in o.location],
            }
            for o in ctx.scene.objects
        ]
        sel_meshes = common.selected_meshes(ctx)
        mesh_info = None
        if sel_meshes:
            mesh_info = common.build_info(sel_meshes, ctx.evaluated_depsgraph_get())
        return {
            "blender": bpy.app.version_string,
            "scene": ctx.scene.name,
            "active_object": ctx.active_object.name if ctx.active_object else None,
            "objects": objs,
            "selected_mesh_info": mesh_info,
            "ludo3d": {
                "pawn_id": s.pawn_id,
                "map_id": s.map_id,
                "dlc_kind": s.dlc_kind,
                "dlc_id": s.dlc_id,
                "dlc_version": s.dlc_version,
                "last_report": s.last_report,
            },
        }

    if name == "blender_run_python":
        code = str(args.get("code") or "")
        if not code.strip():
            raise ValueError("Parameter 'code' kosong")
        import bmesh
        import mathutils
        ns = {"bpy": bpy, "bmesh": bmesh, "mathutils": mathutils, "result": None}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(code, "<ludo3d_mcp>", "exec"), ns, ns)
        return {"stdout": buf.getvalue(), "result": ns.get("result")}

    if name == "blender_viewport_snapshot":
        w = max(128, min(1024, int(args.get("width") or 512)))
        h = max(128, min(1024, int(args.get("height") or 512)))
        scene = ctx.scene
        prev_res_x, prev_res_y = scene.render.resolution_x, scene.render.resolution_y
        prev_fmt = scene.render.image_settings.file_format
        prev_path = scene.render.filepath
        with tempfile.TemporaryDirectory() as td:
            out_png = os.path.join(td, "snap.png")
            scene.render.resolution_x = w
            scene.render.resolution_y = h
            scene.render.image_settings.file_format = "PNG"
            scene.render.filepath = out_png
            try:
                bpy.ops.render.render(write_still=True)
            finally:
                scene.render.resolution_x = prev_res_x
                scene.render.resolution_y = prev_res_y
                scene.render.image_settings.file_format = prev_fmt
                scene.render.filepath = prev_path
            with open(out_png, "rb") as fh:
                b64 = base64.b64encode(fh.read()).decode("ascii")
        return {
            "content": [
                {"type": "image", "data": b64, "mimeType": "image/png"},
                {"type": "text", "text": "Render snapshot %dx%d berhasil" % (w, h)},
            ]
        }

    if name == "blender_ludo_normalize_pawn":
        s.pawn_target_height = float(args.get("target_height", 1.4))
        s.pawn_rotate_z = float(args.get("rotate_z", 0.0))
        res = bpy.ops.ludo3d.normalize_pawn()
        if "FINISHED" not in res:
            raise RuntimeError("normalize_pawn gagal: " + s.last_report)
        role = str(args.get("team_role") or "NONE").upper()
        if role in ("PRIMARY", "ACCENT", "GLOW"):
            bpy.ops.ludo3d.assign_team_role(role=role)
        return {"ok": True, "report": s.last_report}

    if name == "blender_ludo_check_and_decimate":
        s.pawn_target_tris = int(args.get("target_tris", 3900))
        bpy.ops.ludo3d.budget_check()
        if args.get("auto_decimate"):
            bpy.ops.ludo3d.decimate_to_budget()
            bpy.ops.ludo3d.budget_check()
        return {"ok": True, "report": s.last_report}

    if name == "blender_ludo_export_pawn":
        pid = naming.sanitize_id(args.get("pawn_id") or s.pawn_id)
        if not pid:
            raise ValueError("pawn_id wajib diisi")
        s.pawn_id = pid
        s.confirm_overwrite = bool(args.get("overwrite", True))
        res = bpy.ops.ludo3d.export_pawn()
        if "FINISHED" not in res:
            raise RuntimeError("export_pawn gagal: " + s.last_report)
        out_path = os.path.join(common.export_root(ctx), "pawns", pid + ".glb")
        s.dlc_kind = "pawn"
        s.dlc_id = pid
        s.dlc_file_path = out_path
        return {"ok": True, "pawn_id": pid, "file": out_path, "report": s.last_report}

    if name == "blender_ludo_create_dice_template":
        obj = op_dice.build_dice_master_template(
            bpy.context,
            base_hex=str(args.get("base_color") or "#f2f5fb"),
            pip_hex=str(args.get("pip_color") or "#12329e"),
            metallic=float(args.get("metallic", 0.08)),
            roughness=float(args.get("roughness", 0.32)),
            emission_energy=float(args.get("emission_energy", 0.0)),
            pip_emission=float(args.get("pip_emission", 0.0)),
            image_path=str(args.get("image_path") or ""),
        )
        return {"ok": True, "object": obj.name, "materials": [op_dice.BODY_MAT_NAME, op_dice.PIP_MAT_NAME]}

    if name == "blender_ludo_publish_dice":
        s = bpy.context.scene.ludo3d
        did = naming.sanitize_id(args.get("id") or s.dice_id)
        if not did:
            return {"ok": False, "error": "id dadu wajib diisi"}
        s.dice_id = did
        s.dice_title = str(args.get("title") or did.replace("_", " ").title())
        s.dice_show_pips = bool(args.get("show_pips", True))
        s.dlc_unlock_type = str(args.get("unlock_type") or "free")
        s.dlc_cost_vp = int(args.get("cost_vp") or 0)
        res = bpy.ops.ludo3d.publish_dice()
        return {"ok": "FINISHED" in res, "dice_id": did, "report": s.last_report}

    if name == "blender_ludo_export_and_publish":
        kind = str(args.get("kind") or "pawn").lower()
        pkg_id = naming.sanitize_id(args.get("id") or "")
        if not pkg_id:
            raise ValueError("id wajib diisi")
        title = str(args.get("title") or "").strip() or pkg_id.replace("_", " ").title()
        s.confirm_overwrite = True
        if kind == "ludo":
            s.map_id = pkg_id
            s.map_title = title
            res = bpy.ops.ludo3d.export_ludo_board()
            if "FINISHED" not in res:
                raise RuntimeError("export_ludo_board gagal: " + s.last_report)
            fpath = os.path.join(common.export_root(ctx), "ludo", pkg_id + ".json")
        else:
            s.pawn_id = pkg_id
            res = bpy.ops.ludo3d.export_pawn()
            if "FINISHED" not in res:
                raise RuntimeError("export_pawn gagal: " + s.last_report)
            fpath = os.path.join(common.export_root(ctx), "pawns", pkg_id + ".glb")

        ver = int(args.get("version") or 0)
        if ver <= 0:
            pkgs, _ = dlc_client.fetch_live_catalog(preferences.resolve_api_base(ctx), game="ludo3d")
            ver, _ = dlc_client.next_version_for_id(pkgs, pkg_id)

        meta = {
            "id": pkg_id,
            "title": title,
            "description": str(args.get("description") or "").strip(),
            "version": ver,
            "unlock_type": str(args.get("unlock_type") or "free"),
            "cost_vp": int(args.get("cost_vp") or 0),
            "required": "false",
            "active": "true",
        }
        thumb_path = ""
        try:
            from .operators import dlc as op_dlc
            thumb_path = op_dlc.render_auto_thumbnail(ctx, kind, pkg_id)
        except Exception:
            thumb_path = ""

        pub = dlc_client.publish_via_studio_api(
            preferences.resolve_studio_url(ctx),
            preferences.resolve_studio_pin(ctx),
            kind,
            meta,
            fpath,
            thumb_path=thumb_path,
        )
        return {"ok": True, "published": pub}

    raise ValueError("Tool MCP tidak dikenal: " + str(name))
