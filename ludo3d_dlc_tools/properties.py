"""Pengaturan per-scene (disimpan di .blend)."""
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty

try:
    from .utils.naming import DLC_KINDS
except ImportError:
    DLC_KINDS = ("pawn", "map")

_KIND_ITEMS = [(k, k, "") for k in DLC_KINDS]


class LUDO3D_PG_Settings(bpy.types.PropertyGroup):
    pawn_id: StringProperty(name="ID Pion", description="a-z, 0-9, _ (mis. juara_cyber)", default="")
    map_id: StringProperty(name="ID Map", description="a-z, 0-9, _ (mis. pulau_neon)", default="")
    dlc_kind: EnumProperty(name="Kind", items=_KIND_ITEMS, default="pawn")
    dlc_id: StringProperty(name="ID Paket", default="")
    dlc_title: StringProperty(name="Judul", default="")
    dlc_version: IntProperty(name="Versi", min=1, default=1)
    confirm_overwrite: BoolProperty(name="Izinkan timpa file", default=False)
