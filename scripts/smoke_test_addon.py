#!/usr/bin/env python3
"""Uji asap addon TANPA Blender: pakai bpy/bmesh/mathutils palsu (stub) untuk cek import,
register/unregister, dan konvensi dasar (bl_idname, parent panel).
"""
import importlib
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PKG = "ludo3d_dlc_tools"


def make_bpy():
    bpy = types.ModuleType("bpy")
    mk = lambda n: type(n, (), {})
    bpy.types = types.SimpleNamespace(
        Panel=mk("Panel"), Operator=mk("Operator"), AddonPreferences=mk("AddonPreferences"),
        PropertyGroup=mk("PropertyGroup"), UIList=mk("UIList"), Scene=mk("Scene"))
    prop = lambda **kw: ("prop", kw)
    bpy.__path__ = []
    bpy.props = types.ModuleType("bpy.props")
    for n in ("StringProperty", "IntProperty", "BoolProperty", "EnumProperty",
              "FloatProperty", "FloatVectorProperty", "PointerProperty", "CollectionProperty"):
        setattr(bpy.props, n, prop)
    sys.modules["bpy.props"] = bpy.props
    sys.modules["bmesh"] = types.ModuleType("bmesh")
    mu = types.ModuleType("mathutils")
    mu.Euler = mk("Euler")
    mu.Matrix = mk("Matrix")
    mu.Vector = mk("Vector")
    sys.modules["mathutils"] = mu

    reg = []
    bpy.utils = types.ModuleType("bpy.utils")
    bpy.utils.__path__ = []
    bpy.utils.register_class = reg.append
    bpy.utils.unregister_class = lambda c: reg.remove(c)
    prev = types.ModuleType("bpy.utils.previews")
    prev._live = []
    prev.new = lambda: prev._live.append(object()) or prev._live[-1]
    prev.remove = lambda c: prev._live.remove(c)
    bpy.utils.previews = prev
    sys.modules["bpy.utils"] = bpy.utils
    sys.modules["bpy.utils.previews"] = prev
    bpy.path = types.SimpleNamespace(abspath=lambda p: os.path.expanduser(p))
    bpy.context = types.SimpleNamespace(preferences=types.SimpleNamespace(addons={}))
    bpy.app = types.SimpleNamespace(
        version_string="4.2.0",
        timers=types.SimpleNamespace(
            is_registered=lambda f: False,
            register=lambda *a, **k: None,
            unregister=lambda f: None,
        ),
    )
    bpy._reg = reg
    return bpy


def main():
    bpy = make_bpy()
    sys.modules["bpy"] = bpy
    sys.path.insert(0, ROOT)
    mod = importlib.import_module(PKG)
    errs = []

    mod.register()
    n = len(bpy._reg)
    if n != len(mod._CLASSES):
        errs.append("register: %d kelas terdaftar, harap %d" % (n, len(mod._CLASSES)))
    for attr in ("ludo3d", "ludo3d_pawns", "ludo3d_boards"):
        if not hasattr(bpy.types.Scene, attr):
            errs.append("Scene.%s tidak terpasang" % attr)

    if len(bpy.utils.previews._live) != 1:
        errs.append("previews collection tidak dibuat saat register")
    for need in ("ludo3d.open_catalog", "ludo3d.catalog_pick", "ludo3d.catalog_page"):
        if need not in {getattr(c, "bl_idname", None) for c in mod._CLASSES}:
            errs.append("operator %s belum terdaftar" % need)

    ids = {getattr(c, "bl_idname", None) for c in mod._CLASSES}
    for c in mod._CLASSES:
        bid = getattr(c, "bl_idname", None)
        if bid is None:
            continue
        if issubclass(c, bpy.types.Panel) and not bid.startswith("LUDO3D_PT_"):
            errs.append("bl_idname panel salah: %s" % bid)
        if issubclass(c, bpy.types.Operator) and ("." not in bid or bid != bid.lower()):
            errs.append("bl_idname operator harus 'kategori.nama' huruf kecil: %s" % bid)
        par = getattr(c, "bl_parent_id", None)
        if par and par not in ids:
            errs.append("%s: parent %s tidak terdaftar" % (bid, par))
    names = [c.__name__ for c in mod._CLASSES]
    if len(names) != len(set(names)):
        errs.append("nama kelas duplikat")

    mod.unregister()
    if bpy._reg:
        errs.append("unregister: %d kelas tersisa" % len(bpy._reg))
    if bpy.utils.previews._live:
        errs.append("previews collection tidak dibersihkan saat unregister")
    for attr in ("ludo3d", "ludo3d_pawns", "ludo3d_boards"):
        if hasattr(bpy.types.Scene, attr):
            errs.append("Scene.%s tidak terhapus" % attr)

    if errs:
        for e in errs:
            print("[FAIL] " + e)
        return 1
    print("[ OK ] import, register (%d kelas) & unregister bersih" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
