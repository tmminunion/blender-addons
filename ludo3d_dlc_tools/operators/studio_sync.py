"""operators/studio_sync.py — Fase F -> v0.9.0: Satu Pintu 3D Ludo Studio (Tarik & Kirim Pion, Map 1:1, Dadu, Prefab)."""
import json
import math
import os
import re
import tempfile

import bpy

from .. import preferences
from ..utils import board_preview_3d, dlc_client, ludo_board
from . import dice as op_dice
from . import dlc as op_dlc


def _slugify(raw):
    s = re.sub(r"[^a-z0-9_]+", "_", str(raw or "").strip().lower()).strip("_")
    return s[:62]


def _hex_to_rgba(hex_str):
    h = str(hex_str or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (0.5, 0.55, 0.65, 1.0)
    try:
        return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0)
    except ValueError:
        return (0.5, 0.55, 0.65, 1.0)


def _export_dir(context):
    p = preferences.get_prefs(context)
    raw = (p.export_dir if p else "//ludo3d_exports/") or "//ludo3d_exports/"
    out = os.path.abspath(os.path.expanduser(bpy.path.abspath(raw)))
    os.makedirs(out, exist_ok=True)
    return out


class LUDO3D_OT_studio_pull_catalog(bpy.types.Operator):
    bl_idname = "ludo3d.studio_pull_catalog"
    bl_label = "Tarik Katalog dari Studio"
    bl_description = "Ambil daftar Pion, Map Ludo, Dadu, dan Prefab terbaru dari 3D Ludo Studio (satu pintu)"

    def execute(self, context):
        studio_url = preferences.resolve_studio_url(context)
        assets, prefabs, err = dlc_client.fetch_studio_catalog(studio_url, kind="all")
        if err:
            context.scene.ludo3d.studio_sync_report = "ERROR|" + err
            self.report({"ERROR"}, err)
            return {"CANCELLED"}

        pawns_col = context.scene.ludo3d_studio_pawns
        maps_col = context.scene.ludo3d_studio_maps
        dice_col = context.scene.ludo3d_studio_dice
        pawns_col.clear()
        maps_col.clear()
        dice_col.clear()

        for a in assets:
            url = str(a.get("url") or "").strip()
            if not url:
                continue
            kind = str(a.get("kind") or "").strip().lower()
            target = None
            if kind == "pawn":
                target = pawns_col
            elif kind == "ludo":
                target = maps_col
            elif kind == "dice":
                target = dice_col
            if target is None:
                continue
            item = target.add()
            item.item_id = str(a.get("id", ""))
            item.name = str(a.get("title") or item.item_id)
            item.source = "Studio v%s" % a.get("version", 1)
            item.url = url
            item.subtitle = str(a.get("description") or "")

        prefabs_col = context.scene.ludo3d_studio_prefabs
        prefabs_col.clear()
        for pf in prefabs:
            item = prefabs_col.add()
            item.item_id = str(pf.get("id", ""))
            item.name = str(pf.get("title") or item.item_id)
            item.source = "%d prop" % len(pf.get("props") or [])
            item.url = str(pf.get("url", ""))

        msg = "Katalog Studio: %d pion, %d map, %d dadu, %d prefab" % (
            len(pawns_col), len(maps_col), len(dice_col), len(prefabs_col)
        )
        context.scene.ludo3d.studio_sync_report = "OK|" + msg
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_studio_pull_pawn(bpy.types.Operator):
    bl_idname = "ludo3d.studio_pull_pawn"
    bl_label = "Tarik Pion ke Viewport"
    bl_description = "Unduh berkas .glb pion terpilih dari pustaka Studio lalu impor ke Blender"

    def execute(self, context):
        s = context.scene.ludo3d
        pawns = context.scene.ludo3d_studio_pawns
        idx = s.studio_pawn_index
        if idx < 0 or idx >= len(pawns):
            self.report({"WARNING"}, "Tarik katalog dulu lalu pilih 1 pion.")
            return {"CANCELLED"}
        item = pawns[idx]
        if not item.url:
            self.report({"ERROR"}, "URL pion kosong.")
            return {"CANCELLED"}

        cache_dir = os.path.join(_export_dir(context), "_studio_cache")
        dest = os.path.join(cache_dir, item.item_id + ".glb")
        try:
            dlc_client.download_asset_file(item.url, dest)
            bpy.ops.import_scene.gltf(filepath=dest)
        except Exception as exc:
            s.studio_sync_report = "ERROR|Gagal tarik pion: %s" % exc
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        s.pawn_id = item.item_id
        s.dlc_kind = "pawn"
        s.dlc_id = item.item_id
        s.dlc_title = item.name
        s.dlc_file_path = dest
        msg = "Pion '%s' diimpor dari Studio" % item.name
        s.studio_sync_report = "OK|" + msg
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_studio_pull_map(bpy.types.Operator):
    bl_idname = "ludo3d.studio_pull_map"
    bl_label = "Tarik Map 1:1 ke Viewport"
    bl_description = "Unduh JSON map Ludo terpilih dari Studio, isi palet warna, dan bangun papan 3D 1:1 di viewport"

    def execute(self, context):
        s = context.scene.ludo3d
        maps = context.scene.ludo3d_studio_maps
        idx = s.studio_map_index
        if idx < 0 or idx >= len(maps):
            self.report({"WARNING"}, "Tarik katalog dulu lalu pilih 1 map.")
            return {"CANCELLED"}
        item = maps[idx]
        if not item.url:
            self.report({"ERROR"}, "URL map kosong.")
            return {"CANCELLED"}

        cache_dir = os.path.join(_export_dir(context), "_studio_cache")
        dest = os.path.join(cache_dir, "map_" + item.item_id + ".json")
        try:
            dlc_client.download_asset_file(item.url, dest)
            with open(dest, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            s.studio_sync_report = "ERROR|Gagal tarik map: %s" % exc
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        b = data.get("board") or {}
        env = data.get("environment") or {}
        s.map_id = str(data.get("id") or item.item_id)
        s.map_title = str(data.get("title") or item.name)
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

        try:
            board_preview_3d.build_board_3d_preview(context, data)
        except Exception as exc:
            s.studio_sync_report = "ERROR|Gagal bangun preview papan 1:1: %s" % exc
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        s.dlc_kind = "ludo"
        s.dlc_id = s.map_id
        s.dlc_title = s.map_title
        s.dlc_file_path = dest
        msg = "Map 1:1 '%s' ditarik dari Studio! Ubah warna/prop lalu klik Kirim ke Studio." % s.map_title
        s.studio_sync_report = "OK|" + msg
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_studio_pull_dice(bpy.types.Operator):
    bl_idname = "ludo3d.studio_pull_dice"
    bl_label = "Tarik Dadu ke Viewport"
    bl_description = "Unduh skin dadu (gambar/JSON) dari Studio dan tampilkan di Master Template Dadu 3D"

    def execute(self, context):
        s = context.scene.ludo3d
        dice_items = context.scene.ludo3d_studio_dice
        idx = s.studio_dice_index
        if idx < 0 or idx >= len(dice_items):
            self.report({"WARNING"}, "Tarik katalog dulu lalu pilih 1 dadu.")
            return {"CANCELLED"}
        item = dice_items[idx]
        if not item.url:
            self.report({"ERROR"}, "URL dadu kosong.")
            return {"CANCELLED"}

        cache_dir = os.path.join(_export_dir(context), "_studio_cache")
        lower_url = item.url.lower().split("?", 1)[0]
        is_json = lower_url.endswith(".json")
        ext = ".json" if is_json else (".jpg" if lower_url.endswith((".jpg", ".jpeg")) else ".png")
        dest = os.path.join(cache_dir, "dice_" + item.item_id + ext)
        try:
            dlc_client.download_asset_file(item.url, dest)
            if is_json:
                with open(dest, "r", encoding="utf-8") as fh:
                    cfg = json.load(fh)
                op_dice.build_dice_master_template(
                    context,
                    base_hex=cfg.get("base_color", "#f2f5fb"),
                    pip_hex=cfg.get("pip_color", "#1f2433"),
                    metallic=float(cfg.get("metallic", 0.08)),
                    roughness=float(cfg.get("roughness", 0.32)),
                    emission_energy=float(cfg.get("emission_energy", 0.0)),
                    pip_emission=float(cfg.get("pip_emission", 0.0)),
                    show_pips=bool(cfg.get("show_pips", True)),
                )
                s.dice_show_pips = bool(cfg.get("show_pips", True))
            else:
                is_atlas = op_dice._detect_atlas_3x2(dest)
                op_dice.build_dice_master_template(
                    context,
                    image_path=dest,
                    show_pips=not is_atlas,
                    uv_atlas_3x2=is_atlas,
                )
                s.dice_show_pips = not is_atlas
        except Exception as exc:
            s.studio_sync_report = "ERROR|Gagal tarik dadu: %s" % exc
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        s.dice_id = item.item_id
        s.dice_title = item.name
        s.dlc_kind = "dice"
        s.dlc_id = item.item_id
        s.dlc_title = item.name
        s.dlc_file_path = dest
        msg = "Dadu '%s' dimuat ke Master Template!" % item.name
        s.studio_sync_report = "OK|" + msg
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_studio_pull_prefab(bpy.types.Operator):
    bl_idname = "ludo3d.studio_pull_prefab"
    bl_label = "Tarik Prefab ke Viewport"
    bl_description = "Unduh prefab JSON dari Studio (dlc/_prefabs/) dan bangun prop primitifnya di Blender"

    def execute(self, context):
        s = context.scene.ludo3d
        prefabs = context.scene.ludo3d_studio_prefabs
        idx = s.studio_prefab_index
        if idx < 0 or idx >= len(prefabs):
            self.report({"WARNING"}, "Tarik katalog dulu lalu pilih 1 prefab.")
            return {"CANCELLED"}
        item = prefabs[idx]
        if not item.url:
            self.report({"ERROR"}, "URL prefab kosong.")
            return {"CANCELLED"}

        cache_dir = os.path.join(_export_dir(context), "_studio_cache")
        dest = os.path.join(cache_dir, "prefab_" + item.item_id + ".json")
        try:
            dlc_client.download_asset_file(item.url, dest)
            with open(dest, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            s.studio_sync_report = "ERROR|Gagal tarik prefab: %s" % exc
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        props = data.get("props") or []
        if not props:
            self.report({"WARNING"}, "Prefab tidak memiliki prop.")
            return {"CANCELLED"}

        col_name = "Prefab_" + item.item_id
        col = bpy.data.collections.new(col_name)
        context.scene.collection.children.link(col)

        created = 0
        for i, pr in enumerate(props):
            ptype = str(pr.get("type", "block"))
            pos = pr.get("pos") or [0, 0, 0]
            sc = pr.get("scale") or [1, 1, 1]
            rot_y = float(pr.get("rot_y") or 0.0)
            bx, by, bz = float(pos[0]), -float(pos[2]), float(pos[1])
            sx, sy, sz = float(sc[0]), float(sc[2]), float(sc[1])

            if ptype in ("cylinder", "island"):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1.0, location=(bx, by, bz))
            elif ptype == "cone":
                bpy.ops.mesh.primitive_cone_add(radius1=0.5, depth=1.0, location=(bx, by, bz))
            elif ptype == "sphere":
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(bx, by, bz))
            elif ptype == "ring":
                bpy.ops.mesh.primitive_torus_add(major_radius=0.5, minor_radius=0.08, location=(bx, by, bz))
            else:
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, bz))

            obj = context.active_object
            obj.name = "%s_%s_%d" % (item.item_id, ptype, i + 1)
            obj.scale = (sx, sy, sz)
            obj.rotation_euler = (0.0, 0.0, math.radians(rot_y))
            obj["ludo_prop_type"] = ptype
            if pr.get("color"):
                mat = bpy.data.materials.new(name=obj.name + "_mat")
                mat.use_nodes = True
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                if bsdf:
                    bsdf.inputs["Base Color"].default_value = _hex_to_rgba(pr["color"])
                obj.data.materials.append(mat)

            for old_col in list(obj.users_collection):
                old_col.objects.unlink(obj)
            col.objects.link(obj)
            created += 1

        msg = "Prefab '%s' (%d prop) dibuat di koleksi %s" % (item.name, created, col_name)
        s.studio_sync_report = "OK|" + msg
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class LUDO3D_OT_studio_send(bpy.types.Operator):
    bl_idname = "ludo3d.studio_send"
    bl_label = "Kirim & Publish ke Game (via Studio)"
    bl_description = "Satu pintu: auto-export Pion/Map/Dadu dari viewport, validasi di Studio, lalu terbitkan langsung ke Server DLC Game"

    def execute(self, context):
        s = context.scene.ludo3d
        studio_url = preferences.resolve_studio_url(context)
        pin = preferences.resolve_studio_pin(context)
        if not pin:
            msg = "Isi PIN Web Studio dulu di Edit > Preferences > Add-ons > Ludo3D DLC Tools."
            s.studio_sync_report = "ERROR|" + msg
            self.report({"ERROR"}, msg)
            return {"CANCELLED"}

        kind = (s.dlc_kind or "pawn").strip().lower()
        slug = _slugify(s.dlc_id or (s.dice_id if kind == "dice" else (s.map_id if kind == "ludo" else s.pawn_id)) or "aset_blender")
        if len(slug) < 2:
            slug = "aset_blender"
        title = (s.dlc_title or (s.dice_title if kind == "dice" else (s.map_title if kind == "ludo" else "")) or slug.replace("_", " ").title()).strip()

        out_dir = _export_dir(context)
        file_path = ""

        if kind == "pawn":
            file_path = os.path.join(out_dir, slug + ".glb")
            try:
                bpy.ops.export_scene.gltf(
                    filepath=file_path,
                    export_format="GLB",
                    use_selection=bool(context.selected_objects),
                    export_apply=True,
                )
            except Exception as exc:
                s.studio_sync_report = "ERROR|Export GLB gagal: %s" % exc
                self.report({"ERROR"}, str(exc))
                return {"CANCELLED"}
            s.dlc_file_path = file_path

        elif kind == "dice":
            try:
                file_path, _mode, title = op_dice.export_dice_from_scene(
                    context, slug, title, show_pips=bool(s.dice_show_pips)
                )
            except Exception as exc:
                s.studio_sync_report = "ERROR|Export Dadu gagal: %s" % exc
                self.report({"ERROR"}, str(exc))
                return {"CANCELLED"}
            s.dice_id = slug
            s.dice_title = title
            s.dlc_file_path = file_path
            dice_obj = bpy.data.objects.get(op_dice.DICE_OBJ_NAME)
            if dice_obj:
                bpy.ops.object.select_all(action="DESELECT")
                dice_obj.select_set(True)
                context.view_layer.objects.active = dice_obj

        elif kind == "ludo":
            s.map_id = slug
            s.map_title = title
            res_exp = bpy.ops.ludo3d.export_ludo_board()
            if "FINISHED" not in res_exp:
                s.studio_sync_report = "ERROR|Export Papan Ludo gagal. Pastikan palet/ID papan valid."
                self.report({"ERROR"}, "Export Papan Ludo gagal.")
                return {"CANCELLED"}
            file_path = bpy.path.abspath(s.dlc_file_path) if s.dlc_file_path else os.path.join(out_dir, "ludo", slug + ".json")

        else:
            file_path = bpy.path.abspath(s.dlc_file_path) if s.dlc_file_path else ""
            if not file_path or not os.path.isfile(file_path):
                msg = "Pilih File Aset (.json/.png/.ogg) di panel Paket DLC terlebih dahulu."
                s.studio_sync_report = "ERROR|" + msg
                self.report({"ERROR"}, msg)
                return {"CANCELLED"}

        try:
            val = dlc_client.validate_via_studio_api(studio_url, pin, file_path, pkg_id=slug, kind=kind)
        except Exception as exc:
            s.studio_sync_report = "ERROR|" + str(exc)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        lines = []
        sev_map = {"ok": "OK", "warn": "WARN", "fail": "ERROR"}
        for chk in val.get("checks") or []:
            lvl = sev_map.get(chk.get("severity"), "INFO")
            lines.append("%s|%s" % (lvl, chk.get("message", "")))

        if not val.get("ok"):
            lines.insert(0, "ERROR|Validasi GAGAL — publish diblokir oleh Studio")
            s.studio_sync_report = "\n".join(lines)
            self.report({"ERROR"}, "Validasi Studio GAGAL. Perbaiki temuan di laporan.")
            return {"CANCELLED"}

        if not s.studio_auto_publish:
            lines.insert(0, "OK|Lolos validasi Studio (v%s siap publish)" % val.get("nextVersion", 1))
            s.studio_sync_report = "\n".join(lines)
            self.report({"INFO"}, "Lolos validasi Studio! Aktifkan 'Publish otomatis' untuk langsung masuk ke game.")
            return {"FINISHED"}

        # Pastikan map & dadu default required=true agar langsung terunduh otomatis di game
        req_flag = True if kind in ("ludo", "dice") else bool(s.dlc_required)
        admin_key = preferences.resolve_admin_key(context)
        meta = {
            "id": slug,
            "title": title,
            "description": (s.dlc_description or val.get("suggestedDesc") or "").strip(),
            "version": int(val.get("nextVersion") or s.dlc_version or 1),
            "unlock_type": s.dlc_unlock_type or "free",
            "cost_vp": int(s.dlc_cost_vp or 0),
            "qa_status": getattr(s, "dlc_qa_status", "review") or "review",
            "required": "true" if req_flag else "false",
            "active": "true",
        }

        try:
            with tempfile.TemporaryDirectory() as td:
                thumb_png = None
                try:
                    thumb_png = op_dlc.render_auto_thumbnail(
                        context, os.path.join(td, slug + ".png"), width=256, height=256, transparent=(kind != "ludo")
                    )
                except Exception:
                    thumb_png = None
                res = dlc_client.publish_via_studio_api(
                    studio_url, pin, kind, meta, file_path,
                    thumb_path=thumb_png, admin_key=admin_key,
                )
            lines.insert(0, "OK|LIVE di Game (%s v%s): %s" % (kind, res.get("version"), slug))
            s.studio_sync_report = "\n".join(lines)
            self.report({"INFO"}, "LIVE di Game! %s (%s) v%s berhasil terbit via Studio." % (title, kind, res.get("version")))
            return {"FINISHED"}
        except Exception as exc:
            lines.insert(0, "ERROR|Publish gagal: %s" % exc)
            s.studio_sync_report = "\n".join(lines)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


CLASSES = (
    LUDO3D_OT_studio_pull_catalog,
    LUDO3D_OT_studio_pull_pawn,
    LUDO3D_OT_studio_pull_map,
    LUDO3D_OT_studio_pull_dice,
    LUDO3D_OT_studio_pull_prefab,
    LUDO3D_OT_studio_send,
)
