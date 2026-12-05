"""operators/studio_sync.py — Fase F: Tarik dari Studio (pion/prefab) & Kirim ke Studio (export + validasi)."""
import json
import math
import os
import re

import bpy

from .. import preferences
from ..utils import dlc_client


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
    bl_description = "Ambil daftar pion & prefab terbaru dari 3D Ludo Studio (/api/assets/catalog)"

    def execute(self, context):
        studio_url = preferences.resolve_studio_url(context)
        assets, prefabs, err = dlc_client.fetch_studio_catalog(studio_url, kind="all")
        if err:
            context.scene.ludo3d.studio_sync_report = "ERROR|" + err
            self.report({"ERROR"}, err)
            return {"CANCELLED"}

        pawns_col = context.scene.ludo3d_studio_pawns
        pawns_col.clear()
        for a in assets:
            if a.get("kind") != "pawn" or not a.get("url"):
                continue
            item = pawns_col.add()
            item.item_id = str(a.get("id", ""))
            item.name = str(a.get("title") or item.item_id)
            item.source = "Studio v%s" % a.get("version", 1)
            item.url = str(a.get("url", ""))

        prefabs_col = context.scene.ludo3d_studio_prefabs
        prefabs_col.clear()
        for pf in prefabs:
            item = prefabs_col.add()
            item.item_id = str(pf.get("id", ""))
            item.name = str(pf.get("title") or item.item_id)
            item.source = "%d prop" % len(pf.get("props") or [])
            item.url = str(pf.get("url", ""))

        msg = "Katalog Studio ditarik: %d pion, %d prefab" % (len(pawns_col), len(prefabs_col))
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
            # Konversi koordinat Godot/Three.js (X, Y-up, Z) -> Blender (X, -Z, Y-up)
            bx, by, bz = float(pos[0]), -float(pos[2]), float(pos[1])
            sx, sy, sz = float(sc[0]), float(sc[2]), float(sc[1])

            if ptype == "cylinder" or ptype == "island":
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
    bl_label = "Kirim ke Studio (Export + Validasi)"
    bl_description = "Export aset aktif, jalankan validator server Studio, lalu publish otomatis bila lolos"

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
        slug = _slugify(s.dlc_id or s.pawn_id or s.map_id or "aset_blender")
        if len(slug) < 2:
            slug = "aset_blender"

        out_dir = _export_dir(context)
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
            self.report({"INFO"}, "Lolos validasi Studio! Aktifkan 'Publish otomatis' untuk langsung merilis.")
            return {"FINISHED"}

        meta = {
            "id": slug,
            "title": (s.dlc_title or val.get("suggestedTitle") or slug).strip(),
            "description": (s.dlc_description or val.get("suggestedDesc") or "").strip(),
            "version": int(val.get("nextVersion") or s.dlc_version or 1),
            "unlock_type": s.dlc_unlock_type or "free",
            "cost_vp": int(s.dlc_cost_vp or 0),
            "required": "true" if s.dlc_required else "false",
            "active": "true",
        }
        try:
            res = dlc_client.publish_via_studio_api(studio_url, pin, kind, meta, file_path)
            lines.insert(0, "OK|LIVE v%s: %s" % (res.get("version"), res.get("url")))
            s.studio_sync_report = "\n".join(lines)
            self.report({"INFO"}, "Berhasil kirim & publish %s v%s ke Studio!" % (slug, res.get("version")))
            return {"FINISHED"}
        except Exception as exc:
            lines.insert(0, "ERROR|Publish gagal: %s" % exc)
            s.studio_sync_report = "\n".join(lines)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


CLASSES = (
    LUDO3D_OT_studio_pull_catalog,
    LUDO3D_OT_studio_pull_pawn,
    LUDO3D_OT_studio_pull_prefab,
    LUDO3D_OT_studio_send,
)
