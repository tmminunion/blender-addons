"""Operator kontrol MCP Server bawaan Blender (Start/Stop/Token/Copy URL/Test)."""
import json
import secrets
import urllib.request

import bpy

from .. import mcp_server, preferences
from . import common


class LUDO3D_OT_mcp_start(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_start"
    bl_label = "Start MCP Server"
    bl_description = "Jalankan HTTP MCP Server di 127.0.0.1 & ::1 agar bisa di-tunnel lewat Cloudflare"

    def execute(self, context):
        port = preferences.resolve_mcp_port(context)
        token = preferences.resolve_mcp_token(context)
        if not token:
            p = preferences.get_prefs(context)
            token = secrets.token_hex(16)
            if p is not None:
                p.mcp_token = token
        ok, msg = mcp_server.RUNTIME.start(port=port, token=token)
        common.store_report(context, [("OK" if ok else "WARN", msg)])
        self.report({"INFO" if ok else "WARNING"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_mcp_stop(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_stop"
    bl_label = "Stop MCP Server"
    bl_description = "Hentikan HTTP MCP Server lokal di Blender"

    def execute(self, context):
        _, msg = mcp_server.RUNTIME.stop()
        common.store_report(context, [("INFO", msg)])
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_mcp_gen_token(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_gen_token"
    bl_label = "Buat Token Baru"
    bl_description = "Generate token rahasia baru untuk endpoint MCP Cloudflare Tunnel"

    def execute(self, context):
        p = preferences.get_prefs(context)
        if p is None:
            self.report({"ERROR"}, "Preferences addon tidak ditemukan.")
            return {"CANCELLED"}
        p.mcp_token = secrets.token_hex(16)
        if mcp_server.RUNTIME.is_running():
            mcp_server.RUNTIME.token = p.mcp_token
        self.report({"INFO"}, "Token MCP baru dibuat.")
        return {"FINISHED"}


class LUDO3D_OT_mcp_copy_url(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_copy_url"
    bl_label = "Salin URL Endpoint MCP"
    bl_description = "Salin URL lengkap endpoint MCP (/t/<token>/mcp) ke clipboard"

    def execute(self, context):
        port = preferences.resolve_mcp_port(context)
        token = preferences.resolve_mcp_token(context)
        base = preferences.resolve_mcp_public_base(context)
        path = "/t/%s/mcp" % token if token else "/mcp"
        full_url = (base.rstrip("/") + path) if base else ("http://127.0.0.1:%d%s" % (port, path))
        context.window_manager.clipboard = full_url
        common.store_report(context, [("OK", "Disalin: " + full_url)])
        self.report({"INFO"}, "Endpoint MCP disalin ke clipboard.")
        return {"FINISHED"}


class LUDO3D_OT_mcp_test(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_test"
    bl_label = "Test Koneksi MCP"
    bl_description = "Uji koneksi lokal (127.0.0.1) dan domain Cloudflare Tunnel (/health & POST initialize)"

    def execute(self, context):
        port = preferences.resolve_mcp_port(context)
        token = preferences.resolve_mcp_token(context)
        base = preferences.resolve_mcp_public_base(context)
        rep = []

        # 1) Tes lokal
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=4) as r:
                d = json.loads(r.read().decode("utf-8"))
                rep.append(("OK", "Lokal :%d OK (v%s)" % (port, d.get("version", "?"))))
        except Exception as exc:
            rep.append(("FAIL", "Lokal :%d gagal: %s" % (port, exc)))

        # 2) Tes Cloudflare Tunnel jika domain diisi
        if base:
            pub_base = base.rstrip("/")
            try:
                req = urllib.request.Request(pub_base + "/health", headers={"User-Agent": "Ludo3D-Blender-Test"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    d = json.loads(r.read().decode("utf-8"))
                    rep.append(("OK", "Tunnel /health OK (%s)" % d.get("mcp", "ok")))
            except Exception as exc:
                rep.append(("FAIL", "Tunnel /health gagal: %s" % exc))

            path = "/t/%s/mcp" % token if token else "/mcp"
            try:
                body = json.dumps({
                    "jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
                }).encode("utf-8")
                req = urllib.request.Request(
                    pub_base + path, data=body, method="POST",
                    headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "Ludo3D-Blender-Test"},
                )
                with urllib.request.urlopen(req, timeout=8) as r:
                    d = json.loads(r.read().decode("utf-8"))
                    ver = ((d.get("result") or {}).get("protocolVersion")) or "?"
                    rep.append(("OK", "Tunnel MCP initialize OK (proto %s)" % ver))
            except Exception as exc:
                rep.append(("FAIL", "Tunnel MCP POST gagal: %s" % exc))
        else:
            rep.append(("INFO", "Isi 'Domain Cloudflare Tunnel' di Preferences untuk tes publik."))

        common.store_report(context, rep)
        self.report({"INFO"}, rep[-1][1])
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_mcp_start,
    LUDO3D_OT_mcp_stop,
    LUDO3D_OT_mcp_gen_token,
    LUDO3D_OT_mcp_copy_url,
    LUDO3D_OT_mcp_test,
)
