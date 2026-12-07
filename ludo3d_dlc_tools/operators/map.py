"""Operator Modul B — Editor & Export Papan 3D Ludo (Fase 4)."""
import json
import os

import bpy
import math

from bpy.props import EnumProperty

from .. import preferences
from ..utils import board_preview_3d, ludo_board, naming
from . import common


PROP_TYPES = ("island", "ring", "block", "cylinder", "cone", "sphere")


def _marker_type(name):
    lname = name.lower()
    for t in PROP_TYPES:
        if lname.startswith("ludoprop_" + t):
            return t
    return None


def _collect_prop_markers(context):
    """Konversi Empty bernama LudoProp_<jenis>* (island/ring/block/cylinder/cone/sphere) menjadi list props JSON.

    Skala Empty = ukuran objek (lebar X, tinggi Z, kedalaman Y); lokasi = pusat objek.
    Warna per objek bisa diatur lewat custom property `ludo_color` / `ludo_accent` (hex).
    """
    props = []
    s = context.scene.ludo3d
    for obj in context.scene.objects:
        if obj.type != "EMPTY":
            continue
        ptype = _marker_type(obj.name)
        if ptype is None:
            continue
        # Blender (X, Y, Z) -> Godot/glTF (X, Z, -Y)
        loc = obj.location
        scl = obj.scale
        color = obj.get("ludo_color") or ludo_board.rgb_to_hex(s.map_frame_color)
        accent = obj.get("ludo_accent") or ludo_board.rgb_to_hex(s.map_trim_color)
        props.append({
            "type": ptype,
            "pos": [round(loc.x, 3), round(loc.z, 3), round(-loc.y, 3)],
            "scale": [round(scl.x, 3), round(scl.z, 3), round(scl.y, 3)],
            "rot_y": round(math.degrees(obj.rotation_euler.z), 2),
            "color": str(color),
            "accent": str(accent),
        })
    return props




def _spawn_prop_markers_from_json(context, props):
    """Muat daftar props[] dari JSON papan kembali menjadi Empty LudoProp_<jenis>* di viewport."""
    # Hapus Empty LudoProp_* lama agar tidak menumpuk saat memuat ulang papan
    for obj in list(context.scene.objects):
        if obj.type == "EMPTY" and _marker_type(obj.name) is not None:
            bpy.data.objects.remove(obj, do_unlink=True)

    if not props:
        return 0

    col = bpy.data.collections.get("LudoProps")
    if col is None:
        col = bpy.data.collections.new("LudoProps")
        context.scene.collection.children.link(col)

    count = 0
    for idx, pr in enumerate(props):
        if not isinstance(pr, dict):
            continue
        ptype = str(pr.get("type", "")).strip().lower()
        if ptype not in PROP_TYPES:
            continue
        pos = pr.get("pos") or [0, 0, 0]
        sc = pr.get("scale") or [1, 1, 1]
        rot_y = float(pr.get("rot_y") or 0.0)
        # Invers Godot/glTF (X, Y, Z) -> Blender (X, -Z, Y)
        loc = (float(pos[0]), -float(pos[2]), float(pos[1]))
        scl = (float(sc[0]), float(sc[2]), float(sc[1]))

        obj = bpy.data.objects.new("LudoProp_%s_%d" % (ptype, idx + 1), None)
        obj.empty_display_type = "CIRCLE" if ptype == "ring" else ("SPHERE" if ptype in ("island", "sphere") else "CUBE")
        obj.empty_display_size = 0.5
        obj.location = loc
        obj.scale = scl
        obj.rotation_euler = (0.0, 0.0, math.radians(rot_y))
        if pr.get("color"):
            obj["ludo_color"] = str(pr["color"])
        if pr.get("accent"):
            obj["ludo_accent"] = str(pr["accent"])
        col.objects.link(obj)
        count += 1
    return count


class LUDO3D_OT_load_ludo_board(bpy.types.Operator):
    bl_idname = "ludo3d.load_ludo_board"
    bl_label = "Muat Papan dari Project"
    bl_description = "Muat palet warna, tema & preview 3D 1:1 dari modes/ludo/boards/<map_id>.json"

    def execute(self, context):
        s = context.scene.ludo3d
        bid = naming.sanitize_id(s.map_id)
        if not bid:
            self.report({"ERROR"}, "Isi ID Papan terlebih dahulu (mis. candi_nusantara).")
            return {"CANCELLED"}
        path = os.path.join(preferences.project_dir(context), "modes", "ludo", "boards", bid + ".json")
        if not os.path.isfile(path):
            self.report({"ERROR"}, "File tidak ditemukan: " + path)
            return {"CANCELLED"}
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            self.report({"ERROR"}, "Gagal baca JSON: %s" % exc)
            return {"CANCELLED"}

        b = data.get("board") or {}
        env = data.get("environment") or {}
        s.map_id = str(data.get("id") or bid)
        s.map_title = str(data.get("title") or bid)
        cs = str(b.get("center_style") or "").strip().lower()
        if cs in ludo_board.CENTER_STYLES:
            s.map_center_style = cs
        yd = str(b.get("yard_deco") or "none").strip().lower() or "none"
        if yd in ludo_board.YARD_DECOS:
            s.map_yard_deco = yd
        ts = str(b.get("tile_style") or "default").strip().lower() or "default"
        if ts in ludo_board.TILE_STYLES:
            s.map_tile_style = ts
        ev = b.get("elevation")
        if isinstance(ev, dict):
            es = str(ev.get("style") or "flat").strip().lower()
            s.map_elevation_style = es if es in ludo_board.ELEVATION_STYLES else "flat"
            if ev.get("amp") is not None:
                s.map_elevation_amp = float(ev["amp"])
        else:
            s.map_elevation_style = "flat"
        if b.get("yard_elevation") is not None:
            s.map_yard_elevation = float(b["yard_elevation"])
        if b.get("home_step_rise") is not None:
            s.map_home_step_rise = float(b["home_step_rise"])

        s.map_frame_color = ludo_board.hex_to_rgb(b.get("frame_color"), s.map_frame_color)
        s.map_trim_color = ludo_board.hex_to_rgb(b.get("trim_color"), s.map_trim_color)
        s.map_tile_color = ludo_board.hex_to_rgb(b.get("tile_color"), s.map_tile_color)
        s.map_tile_alt_color = ludo_board.hex_to_rgb(b.get("tile_alt_color"), s.map_tile_alt_color)
        s.map_center_color = ludo_board.hex_to_rgb(b.get("center_color"), s.map_center_color)
        s.map_sky_top = ludo_board.hex_to_rgb(env.get("sky_top"), s.map_sky_top)
        s.map_sky_horizon = ludo_board.hex_to_rgb(env.get("sky_horizon"), s.map_sky_horizon)

        tcols = b.get("team_colors") or []
        if len(tcols) >= 4:
            s.map_team_0 = ludo_board.hex_to_rgb(tcols[0], s.map_team_0)
            s.map_team_1 = ludo_board.hex_to_rgb(tcols[1], s.map_team_1)
            s.map_team_2 = ludo_board.hex_to_rgb(tcols[2], s.map_team_2)
            s.map_team_3 = ludo_board.hex_to_rgb(tcols[3], s.map_team_3)

        board_preview_3d.build_board_3d_preview(context, data)
        n_props = _spawn_prop_markers_from_json(context, data.get("props") or [])

        common.store_report(context, [("OK", "Papan 1:1 '%s' dimuat (%d prop Empty)" % (s.map_id, n_props))])
        self.report({"INFO"}, "Papan 1:1 '%s' dimuat." % s.map_id)
        return {"FINISHED"}


class LUDO3D_OT_add_board_marker(bpy.types.Operator):
    bl_idname = "ludo3d.add_board_marker"
    bl_label = "Tambah Marker Prop"
    bl_description = "Tambahkan Empty penanda prop (pulau/ring/blok/silinder/kerucut/bola) di viewport"
    bl_options = {"REGISTER", "UNDO"}

    marker_type: EnumProperty(
        name="Jenis",
        items=[
            ("island", "Pulau", ""),
            ("ring", "Ring", ""),
            ("block", "Blok", ""),
            ("cylinder", "Silinder", ""),
            ("cone", "Kerucut", ""),
            ("sphere", "Bola", ""),
        ],
        default="island",
    )

    def execute(self, context):
        t = self.marker_type
        display = {"block": "CUBE", "cylinder": "CIRCLE", "cone": "CONE", "sphere": "SPHERE"}.get(t, "PLAIN_AXES")
        if t == "island":
            loc, scl = (0.0, 0.0, -1.5), (18.5, 18.5, 2.3)
        elif t == "ring":
            loc, scl = (0.0, 0.0, -0.35), (10.8, 10.8, 0.14)
        else:
            # Di luar papan (Godot z=+11 -> Blender y=-11), pusat setinggi separuh tinggi
            loc, scl = (0.0, -11.0, 1.0), (2.0, 2.0, 2.0)
        bpy.ops.object.empty_add(type=display, location=loc)
        obj = context.active_object
        obj.name = "LudoProp_" + t
        obj.scale = scl
        if t not in ("island", "ring"):
            obj.empty_display_size = 0.5  # skala 1 = ukuran 1 unit penuh
        self.report({"INFO"}, "Marker %s ditambahkan (Extrude = ubah Scale, E/S di viewport)." % obj.name)
        return {"FINISHED"}


class LUDO3D_OT_export_ludo_board(bpy.types.Operator):
    bl_idname = "ludo3d.export_ludo_board"
    bl_label = "Export Papan Ludo (.JSON)"
    bl_description = "Export konfigurasi papan 3D Ludo ke <export>/ludo/<id>.json + validasi otomatis"

    def execute(self, context):
        s = context.scene.ludo3d
        bid = naming.sanitize_id(s.map_id)
        if not bid or len(bid) < 2:
            self.report({"ERROR"}, "ID Papan tidak valid (gunakan a-z, 0-9, _, min 2 karakter).")
            return {"CANCELLED"}

        title = (s.map_title or "").strip() or bid.replace("_", " ").title()
        data = ludo_board.default_ludo_board(bid, title)
        data["board"].update({
            "frame_color": ludo_board.rgb_to_hex(s.map_frame_color),
            "trim_color": ludo_board.rgb_to_hex(s.map_trim_color),
            "tile_color": ludo_board.rgb_to_hex(s.map_tile_color),
            "tile_alt_color": ludo_board.rgb_to_hex(s.map_tile_alt_color),
            "center_color": ludo_board.rgb_to_hex(s.map_center_color),
            "team_colors": [
                ludo_board.rgb_to_hex(s.map_team_0),
                ludo_board.rgb_to_hex(s.map_team_1),
                ludo_board.rgb_to_hex(s.map_team_2),
                ludo_board.rgb_to_hex(s.map_team_3),
            ],
            "yard_elevation": round(float(s.map_yard_elevation), 3),
            "home_step_rise": round(float(s.map_home_step_rise), 3),
            "center_style": s.map_center_style,
            "yard_deco": "" if s.map_yard_deco == "none" else s.map_yard_deco,
        })
        if s.map_tile_style != "default":
            data["board"]["tile_style"] = s.map_tile_style
        if s.map_elevation_style != "flat":
            data["board"]["elevation"] = {
                "style": s.map_elevation_style,
                "amp": round(float(s.map_elevation_amp), 3),
            }
        data["environment"] = {
            "sky_top": ludo_board.rgb_to_hex(s.map_sky_top),
            "sky_horizon": ludo_board.rgb_to_hex(s.map_sky_horizon),
        }
        data["props"] = _collect_prop_markers(context)

        checks = ludo_board.check_ludo_board(data)
        if common.worst(checks) == "FAIL":
            common.store_report(context, checks)
            self.report({"ERROR"}, "Validasi papan gagal; cek Laporan di panel.")
            return {"CANCELLED"}

        out_dir = os.path.join(common.export_root(context), "ludo")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, bid + ".json")
        if os.path.exists(out_path) and not s.confirm_overwrite:
            self.report({"ERROR"}, "File sudah ada (%s). Centang 'Izinkan timpa file' untuk menimpa." % out_path)
            return {"CANCELLED"}

        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")

        # Sinkronkan otomatis ke panel Paket DLC agar tinggal 1-klik publish
        s.dlc_kind = "ludo"
        s.dlc_id = bid
        s.dlc_title = title
        s.dlc_file_path = out_path

        checks.append(("INFO", "Tersimpan: " + out_path))
        common.store_report(context, checks)
        self.report({"INFO"}, "Export papan sukses: " + out_path)
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_load_ludo_board,
    LUDO3D_OT_add_board_marker,
    LUDO3D_OT_export_ludo_board,
)
