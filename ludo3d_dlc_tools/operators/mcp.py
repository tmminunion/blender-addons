"""Operator kontrol MCP Server bawaan Blender (Start/Stop/Token/Copy URL)."""
import secrets

import bpy

from .. import mcp_server, preferences


class LUDO3D_OT_mcp_start(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_start"
    bl_label = "Start MCP Server"
    bl_description = "Jalankan HTTP MCP Server di 127.0.0.1 agar bisa di-tunnel lewat Cloudflare"

    def execute(self, context):
        port = preferences.resolve_mcp_port(context)
        token = preferences.resolve_mcp_token(context)
        if not token:
            p = preferences.get_prefs(context)
            token = secrets.token_hex(16)
            if p is not None:
                p.mcp_token = token
        ok, msg = mcp_server.RUNTIME.start(port=port, token=token)
        self.report({"INFO" if ok else "WARNING"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_mcp_stop(bpy.types.Operator):
    bl_idname = "ludo3d.mcp_stop"
    bl_label = "Stop MCP Server"
    bl_description = "Hentikan HTTP MCP Server lokal di Blender"

    def execute(self, context):
        _, msg = mcp_server.RUNTIME.stop()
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
    bl_description = "Salin path endpoint MCP (/t/<token>/mcp) ke clipboard untuk konfigurasi Cloudflare"

    def execute(self, context):
        port = preferences.resolve_mcp_port(context)
        token = preferences.resolve_mcp_token(context)
        base = preferences.resolve_mcp_public_base(context)
        path = "/t/%s/mcp" % token if token else "/mcp"
        full_url = (base.rstrip("/") + path) if base else ("http://127.0.0.1:%d%s" % (port, path))
        context.window_manager.clipboard = full_url
        self.report({"INFO"}, "Endpoint MCP disalin ke clipboard.")
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_mcp_start,
    LUDO3D_OT_mcp_stop,
    LUDO3D_OT_mcp_gen_token,
    LUDO3D_OT_mcp_copy_url,
)
