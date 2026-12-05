"""Preferences addon (Edit > Preferences > Add-ons > Ludo3D DLC Tools)."""
import os

import bpy
from bpy.props import StringProperty

DEFAULT_API_BASE = "https://thecuptip.nufat.id"
ADMIN_KEY_ENV = "LUDO3D_ADMIN_KEY"


class LUDO3D_AP_Preferences(bpy.types.AddonPreferences):
    # __package__ benar baik sebagai addon biasa maupun Extension (bl_ext.*)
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
    api_base: StringProperty(
        name="API Base",
        description="Server DLC (endpoint /api/dlc?game=ludo3d)",
        default=DEFAULT_API_BASE,
    )
    admin_key: StringProperty(
        name="Admin Key",
        description=("Kunci Admin Panel untuk upload DLC. Disimpan polos di userpref Blender; "
                     "lebih aman pakai environment variable " + ADMIN_KEY_ENV),
        subtype="PASSWORD",
        default="",
    )

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "project_path")
        col.prop(self, "export_dir")
        col.separator()
        col.prop(self, "api_base")
        col.prop(self, "admin_key")
        if os.environ.get(ADMIN_KEY_ENV):
            col.label(text="Admin key dari environment variable dipakai (prefs diabaikan).", icon="INFO")
        else:
            col.label(text="Kosongkan jika tidak upload. Jangan bagikan file userpref Anda.", icon="ERROR")


def get_prefs(context=None):
    ctx = context or bpy.context
    addon = ctx.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def resolve_admin_key(context=None):
    """Env var menang atas prefs. Jangan pernah dicetak/di-log."""
    env = os.environ.get(ADMIN_KEY_ENV, "").strip()
    if env:
        return env
    p = get_prefs(context)
    return (p.admin_key or "").strip() if p else ""


def project_dir(context=None):
    p = get_prefs(context)
    raw = p.project_path if p else "~/3d-ludo"
    return os.path.abspath(os.path.expanduser(bpy.path.abspath(raw)))
