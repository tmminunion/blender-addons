"""Operator Modul C — Paket DLC, Cek Katalog Live, Auto-Thumbnail, dan 1-Klik Publish (Fase 5)."""
import os
import tempfile

import bpy
from bpy.props import EnumProperty

from .. import preferences
from ..utils import dlc_client, manifest, naming
from . import common


def render_auto_thumbnail(context, out_png, width=256, height=256, transparent=True):
    """Render cepat thumbnail PNG 256x256 dari kamera aktif agar kartu DLC di game punya gambar."""
    scene = context.scene
    if scene.camera is None:
        return None
    prev_x, prev_y = scene.render.resolution_x, scene.render.resolution_y
    prev_pct = scene.render.resolution_percentage
    prev_fmt = scene.render.image_settings.file_format
    prev_cmode = scene.render.image_settings.color_mode
    prev_path = scene.render.filepath
    prev_trans = scene.render.film_transparent
    try:
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        scene.render.film_transparent = bool(transparent)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        return out_png if os.path.isfile(out_png) else None
    except Exception:
        return None
    finally:
        scene.render.resolution_x = prev_x
        scene.render.resolution_y = prev_y
        scene.render.resolution_percentage = prev_pct
        scene.render.image_settings.file_format = prev_fmt
        scene.render.image_settings.color_mode = prev_cmode
        scene.render.film_transparent = prev_trans
        scene.render.filepath = prev_path


def _resolve_asset_file(context):
    s = context.scene.ludo3d
    raw = (s.dlc_file_path or "").strip()
    if raw:
        return os.path.abspath(os.path.expanduser(bpy.path.abspath(raw)))
    pkg_id = naming.sanitize_id(s.dlc_id or (s.pawn_id if s.dlc_kind == "pawn" else s.map_id))
    if not pkg_id:
        return ""
    if s.dlc_kind == "pawn":
        return os.path.join(common.export_root(context), "pawns", pkg_id + ".glb")
    if s.dlc_kind == "ludo":
        return os.path.join(common.export_root(context), "ludo", pkg_id + ".json")
    return ""


class LUDO3D_OT_check_live_dlc(bpy.types.Operator):
    bl_idname = "ludo3d.check_live_dlc"
    bl_label = "Cek Katalog Live & Versi"
    bl_description = "Ambil daftar DLC aktif di server untuk cek duplikat ID dan naikkan versi otomatis"

    def execute(self, context):
        s = context.scene.ludo3d
        api_base = preferences.resolve_api_base(context)
        pkgs, err = dlc_client.fetch_live_catalog(api_base, game="ludo3d")
        if err:
            common.store_report(context, [("FAIL", err)])
            self.report({"ERROR"}, err)
            return {"CANCELLED"}

        pkg_id = naming.sanitize_id(s.dlc_id or (s.pawn_id if s.dlc_kind == "pawn" else s.map_id))
        report = [("OK", "Katalog live termuat (%d paket ludo3d)" % len(pkgs))]
        if pkg_id:
            s.dlc_id = pkg_id
            next_ver, existing = dlc_client.next_version_for_id(pkgs, pkg_id)
            s.dlc_version = next_ver
            if existing:
                report.append(("INFO", "ID '%s' sudah ada (v%s) -> otomatis naik ke v%d" % (pkg_id, existing.get("version"), next_ver)))
                if not s.dlc_title and existing.get("title"):
                    s.dlc_title = str(existing["title"])
            else:
                report.append(("INFO", "ID '%s' belum ada di server (DLC baru v1)" % pkg_id))

        common.store_report(context, report)
        self.report({"INFO"}, report[-1][1])
        return {"FINISHED"}


class LUDO3D_OT_build_dlc_package(bpy.types.Operator):
    bl_idname = "ludo3d.build_dlc_package"
    bl_label = "Buat Paket ZIP + Manifest"
    bl_description = "Hitung SHA-256, tulis manifest.json, dan bungkus ZIP di folder exports/dlc/"

    def execute(self, context):
        s = context.scene.ludo3d
        fpath = _resolve_asset_file(context)
        pkg_id = naming.sanitize_id(s.dlc_id or (s.pawn_id if s.dlc_kind == "pawn" else s.map_id))
        if not pkg_id:
            self.report({"ERROR"}, "ID Paket wajib diisi.")
            return {"CANCELLED"}
        entry, errs = manifest.build_entry(
            file_path=fpath,
            kind=s.dlc_kind,
            pkg_id=pkg_id,
            version=s.dlc_version,
            title=(s.dlc_title or "").strip() or pkg_id.replace("_", " ").title(),
            url=(s.dlc_public_url or "").strip(),
            required=1 if s.dlc_required else 0,
            active=1,
        )
        if not entry or errs:
            common.store_report(context, [("FAIL", e) for e in errs])
            self.report({"ERROR"}, "; ".join(errs))
            return {"CANCELLED"}

        entry["unlock_type"] = s.dlc_unlock_type
        entry["cost_vp"] = int(s.dlc_cost_vp) if s.dlc_unlock_type == "shop" else 0
        entry["description"] = (s.dlc_description or "").strip()
        entry["target_games"] = "ludo3d"

        out_zip = os.path.join(common.export_root(context), "dlc", "%s_v%d.zip" % (pkg_id, entry["version"]))
        if os.path.exists(out_zip) and not s.confirm_overwrite:
            self.report({"ERROR"}, "ZIP sudah ada (%s). Centang 'Izinkan timpa file'." % out_zip)
            return {"CANCELLED"}

        dlc_client.create_dlc_zip(fpath, entry, out_zip)
        common.store_report(context, [
            ("OK", "Paket ZIP dibuat: " + os.path.basename(out_zip)),
            ("INFO", "SHA-256: " + entry["sha256"][:20] + "..."),
        ])
        self.report({"INFO"}, "Paket DLC siap: " + out_zip)
        return {"FINISHED"}


class LUDO3D_OT_publish_via_studio(bpy.types.Operator):
    bl_idname = "ludo3d.publish_via_studio"
    bl_label = "Publish 1-Klik via Web Studio"
    bl_description = "Auto-render thumbnail PNG + upload aset ke 3D Ludo Studio -> otomatis push GitHub & live ke game!"

    def execute(self, context):
        s = context.scene.ludo3d
        if s.dlc_kind not in ("pawn", "ludo", "dice"):
            self.report({"ERROR"}, "1-Klik via Studio saat ini mendukung kind 'pawn' (.glb) dan 'ludo' (.json).")
            return {"CANCELLED"}

        fpath = _resolve_asset_file(context)
        pkg_id = naming.sanitize_id(s.dlc_id or (s.pawn_id if s.dlc_kind == "pawn" else s.map_id))
        if not pkg_id or not fpath or not os.path.isfile(fpath):
            self.report({"ERROR"}, "Pastikan ID Paket dan File Aset valid (export dulu pion/papan).")
            return {"CANCELLED"}

        studio_url = preferences.resolve_studio_url(context)
        studio_pin = preferences.resolve_studio_pin(context)
        admin_key = preferences.resolve_admin_key(context)
        meta = {
            "id": pkg_id,
            "title": (s.dlc_title or "").strip() or pkg_id.replace("_", " ").title(),
            "description": (s.dlc_description or "").strip(),
            "version": int(s.dlc_version),
            "unlock_type": s.dlc_unlock_type,
            "cost_vp": int(s.dlc_cost_vp) if s.dlc_unlock_type == "shop" else 0,
            "qa_status": getattr(s, "dlc_qa_status", "review") or "review",
            "required": "true" if s.dlc_required else "false",
            "active": "true",
        }

        with tempfile.TemporaryDirectory() as td:
            thumb_png = render_auto_thumbnail(
                context,
                os.path.join(td, pkg_id + ".png"),
                width=256,
                height=256,
                transparent=(s.dlc_kind in ("pawn", "dice")),
            )
            try:
                res = dlc_client.publish_via_studio_api(
                    studio_url, studio_pin, s.dlc_kind, meta, fpath,
                    thumb_path=thumb_png, admin_key=admin_key,
                )
            except Exception as exc:
                common.store_report(context, [("FAIL", str(exc))])
                self.report({"ERROR"}, str(exc))
                return {"CANCELLED"}

        rep = [
            ("OK", "LIVE di Game! %s v%s (%s KB)" % (res.get("id", pkg_id), res.get("version", s.dlc_version), res.get("size_kb", "?"))),
            ("INFO", "URL: " + str(res.get("url", ""))),
        ]
        if res.get("thumb_url"):
            rep.append(("OK", "Thumbnail otomatis terpasang!"))
        common.store_report(context, rep)
        self.report({"INFO"}, "DLC %s v%s (+ thumbnail) berhasil dipublikasikan!" % (pkg_id, res.get("version", s.dlc_version)))
        return {"FINISHED"}


class LUDO3D_OT_quick_export_publish(bpy.types.Operator):
    bl_idname = "ludo3d.quick_export_publish"
    bl_label = "Export & Publish ke DLC"
    bl_description = "1-Klik: Export aset + auto-render thumbnail PNG -> cek versi -> langsung publish LIVE ke game!"

    kind: EnumProperty(
        name="Jenis",
        items=[("pawn", "Pion", ""), ("ludo", "Papan Ludo", "")],
        default="pawn",
    )

    def execute(self, context):
        s = context.scene.ludo3d
        prev_ow = s.confirm_overwrite
        s.confirm_overwrite = True
        try:
            if self.kind == "ludo":
                res_exp = bpy.ops.ludo3d.export_ludo_board()
            else:
                res_exp = bpy.ops.ludo3d.export_pawn()
        finally:
            s.confirm_overwrite = prev_ow

        if "FINISHED" not in res_exp:
            return {"CANCELLED"}

        pkgs, _ = dlc_client.fetch_live_catalog(preferences.resolve_api_base(context), game="ludo3d")
        if pkgs and s.dlc_id:
            next_ver, _ = dlc_client.next_version_for_id(pkgs, s.dlc_id)
            s.dlc_version = next_ver

        return bpy.ops.ludo3d.publish_via_studio()


class LUDO3D_OT_publish_direct_dlc(bpy.types.Operator):
    bl_idname = "ludo3d.publish_direct_dlc"
    bl_label = "Register Langsung ke /api/dlc"
    bl_description = "Kirim metadata DLC langsung ke server thecuptip.nufat.id (membutuhkan URL Publik + Admin Key)"

    def execute(self, context):
        s = context.scene.ludo3d
        fpath = _resolve_asset_file(context)
        pkg_id = naming.sanitize_id(s.dlc_id)
        pub_url = (s.dlc_public_url or "").strip()
        if not pub_url.startswith("http"):
            self.report({"ERROR"}, "Isi URL Publik file terlebih dahulu (atau gunakan Publish 1-Klik via Web Studio).")
            return {"CANCELLED"}

        entry, errs = manifest.build_entry(
            file_path=fpath,
            kind=s.dlc_kind,
            pkg_id=pkg_id,
            version=s.dlc_version,
            title=(s.dlc_title or "").strip() or pkg_id.replace("_", " ").title(),
            url=pub_url,
            required=1 if s.dlc_required else 0,
            active=1,
        )
        if not entry or errs:
            common.store_report(context, [("FAIL", e) for e in errs])
            self.report({"ERROR"}, "; ".join(errs))
            return {"CANCELLED"}

        entry["unlock_type"] = s.dlc_unlock_type
        entry["cost_vp"] = int(s.dlc_cost_vp) if s.dlc_unlock_type == "shop" else 0
        entry["description"] = (s.dlc_description or "").strip()
        entry["size_bytes"] = os.path.getsize(fpath)
        entry["target_games"] = "ludo3d"

        try:
            dlc_client.publish_direct_to_dlc_server(
                preferences.resolve_api_base(context),
                preferences.resolve_admin_key(context),
                entry,
            )
        except Exception as exc:
            common.store_report(context, [("FAIL", str(exc))])
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        common.store_report(context, [("OK", "Terdaftar di /api/dlc: %s v%d" % (entry["id"], entry["version"]))])
        self.report({"INFO"}, "DLC %s v%d terdaftar!" % (entry["id"], entry["version"]))
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_check_live_dlc,
    LUDO3D_OT_build_dlc_package,
    LUDO3D_OT_publish_via_studio,
    LUDO3D_OT_quick_export_publish,
    LUDO3D_OT_publish_direct_dlc,
)
