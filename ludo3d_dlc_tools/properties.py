"""Pengaturan per-scene (disimpan di .blend)."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

try:
    from .utils.naming import DLC_KINDS
except ImportError:
    DLC_KINDS = ("pawn", "map")

_KIND_ITEMS = [(k, k, "") for k in DLC_KINDS]


class LUDO3D_PG_Settings(bpy.types.PropertyGroup):
    pawn_id: StringProperty(name="ID Pion", description="a-z, 0-9, _ (mis. juara_cyber)", default="")
    pawn_target_height: FloatProperty(
        name="Tinggi Target", description="Game menskalakan pion DLC ke ~1.40, jadi 1.4 paling aman",
        min=0.2, max=5.0, default=1.4, precision=2)
    pawn_rotate_z: FloatProperty(
        name="Putar Z (derajat)", description="Putar saat normalisasi. Pion harus menghadap -Y di Blender (= +Z di Godot)",
        min=-360.0, max=360.0, default=0.0)
    pawn_target_tris: IntProperty(name="Target Tris", min=200, max=100000, default=3900)
    last_report: StringProperty(name="Laporan", default="")
    map_id: StringProperty(name="ID Map", description="a-z, 0-9, _ (mis. pulau_neon)", default="")
    dlc_kind: EnumProperty(name="Kind", items=_KIND_ITEMS, default="pawn")
    dlc_id: StringProperty(name="ID Paket", default="")
    dlc_title: StringProperty(name="Judul", default="")
    dlc_version: IntProperty(name="Versi", min=1, default=1)
    confirm_overwrite: BoolProperty(name="Izinkan timpa file", default=False)
