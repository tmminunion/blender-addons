"""Preferences addon (Edit > Preferences > Add-ons > Ludo3D DLC Tools)."""
import os

import bpy
from bpy.props import IntProperty, StringProperty

DEFAULT_API_BASE = "https://thecuptip.nufat.id"
DEFAULT_STUDIO_URL = "https://3d-ludo-studio.vercel.app"
ADMIN_KEY_ENV = "LUDO3D_ADMIN_KEY"
STUDIO_PIN_ENV = "LUDO3D_STUDIO_PIN"
MCP_TOKEN_ENV = "LUDO3D_MCP_TOKEN"


class LUDO3D_AP_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    project_path: StringProperty(
        name="Project 3d-ludo",
        description="Folder project Godot 3d-ludo (berisi project.godot)",
        subtype="DIR_PATH",
        default="~/3d-ludo",
    )
    export_dir: StringProperty(
        name="Folder Export",
        description="Tujuan hasil export GLB/JSON/paket DLC",
        subtype="DIR_PATH",
        default="//ludo3d_exports/",
    )
    studio_url: StringProperty(
        name="Web Studio URL",
        description="URL 3D Ludo Studio Next.js untuk 1-klik publish (otomatis upload GitHub + server DLC)",
        default=DEFAULT_STUDIO_URL,
    )
    studio_pin: StringProperty(
        name="PIN Web Studio",
        description=("PIN login Web Studio. Lebih aman pakai environment variable " + STUDIO_PIN_ENV),
        subtype="PASSWORD",
        default="",
    )
    api_base: StringProperty(
        name="DLC Server URL",
        description="Server DLC langsung (endpoint /api/dlc?game=ludo3d)",
        default=DEFAULT_API_BASE,
    )
    admin_key: StringProperty(
        name="Admin Key (Langsung)",
        description=("Kunci Admin Panel untuk publish langsung ke /api/dlc (tanpa Studio). "
                     "Lebih aman pakai env " + ADMIN_KEY_ENV),
        subtype="PASSWORD",
        default="",
    )
    mcp_port: IntProperty(
        name="MCP Port Lokal",
        description="Port HTTP MCP di 127.0.0.1 (arahkan Cloudflare Tunnel ke http://127.0.0.1:<port>)",
        min=1024, max=65535, default=9876,
    )
    mcp_token: StringProperty(
        name="MCP Secret Token",
        description="Token autentikasi MCP (/t/<token>/mcp atau Authorization: Bearer <token>)",
        subtype="PASSWORD",
        default="",
    )
    mcp_public_base: StringProperty(
        name="Domain Cloudflare Tunnel",
        description="Opsional: domain publik Cloudflare Tunnel Anda (mis. https://blender-mcp.nufat.id)",
        default="",
    )

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "project_path")
        col.prop(self, "export_dir")
        col.separator()
        col.label(text="MCP Server (untuk Cloudflare Tunnel Desktop):", icon="NETWORK_DRIVE")
        col.prop(self, "mcp_port")
        col.prop(self, "mcp_token")
        col.prop(self, "mcp_public_base")
        col.separator()
        col.label(text="1-Klik Publish via 3D Ludo Studio (Direkomendasikan):", icon="URL")
        col.prop(self, "studio_url")
        col.prop(self, "studio_pin")
        if os.environ.get(STUDIO_PIN_ENV):
            col.label(text="PIN Studio dari env " + STUDIO_PIN_ENV + " dipakai.", icon="INFO")
        col.separator()
        col.label(text="Atau Publish Langsung ke Server DLC:", icon="WORLD")
        col.prop(self, "api_base")
        col.prop(self, "admin_key")
        if os.environ.get(ADMIN_KEY_ENV):
            col.label(text="Admin key dari environment variable dipakai (prefs diabaikan).", icon="INFO")


def get_prefs(context=None):
    ctx = context or bpy.context
    addon = ctx.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def resolve_admin_key(context=None):
    env = os.environ.get(ADMIN_KEY_ENV, "").strip()
    if env:
        return env
    p = get_prefs(context)
    return (p.admin_key or "").strip() if p else ""


def resolve_studio_pin(context=None):
    env = os.environ.get(STUDIO_PIN_ENV, "").strip()
    if env:
        return env
    p = get_prefs(context)
    return (p.studio_pin or "").strip() if p else ""


def resolve_studio_url(context=None):
    p = get_prefs(context)
    raw = (p.studio_url or "").strip() if p else ""
    return raw or DEFAULT_STUDIO_URL


def resolve_api_base(context=None):
    p = get_prefs(context)
    raw = (p.api_base or "").strip() if p else ""
    return raw or DEFAULT_API_BASE


def resolve_mcp_port(context=None):
    p = get_prefs(context)
    return int(p.mcp_port) if p else 9876


def resolve_mcp_token(context=None):
    env = os.environ.get(MCP_TOKEN_ENV, "").strip()
    if env:
        return env
    p = get_prefs(context)
    return (p.mcp_token or "").strip() if p else ""


def resolve_mcp_public_base(context=None):
    p = get_prefs(context)
    return (p.mcp_public_base or "").strip() if p else ""


def project_dir(context=None):
    p = get_prefs(context)
    raw = p.project_path if p else "~/3d-ludo"
    return os.path.abspath(os.path.expanduser(bpy.path.abspath(raw)))
