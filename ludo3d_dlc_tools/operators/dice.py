"""Master Template Dadu 3D Ludo: tinggal ganti gambar tekstur atau material, lalu 1-klik Export & Publish DLC."""

import json
import math
import os
import shutil
import tempfile

import bmesh
import bpy
from mathutils import Vector

from .. import preferences
from ..utils import dlc_client, naming
from . import common, dlc as op_dlc

DICE_COL_NAME = "Ludo3D_Dice_Master"
DICE_OBJ_NAME = "LudoDice_Master"
BODY_MAT_NAME = "LudoDice_BodyMat"
PIP_MAT_NAME = "LudoDice_PipMat"

# Koordinat pip 2D (-1..1) pada tiap sisi dadu standar (jumlah sisi berlawanan = 7)
_PIP_LAYOUT = {
    1: [(0.0, 0.0)],
    2: [(-0.46, -0.46), (0.46, 0.46)],
    3: [(-0.48, -0.48), (0.0, 0.0), (0.48, 0.48)],
    4: [(-0.46, -0.46), (0.46, -0.46), (-0.46, 0.46), (0.46, 0.46)],
    5: [(-0.48, -0.48), (0.48, -0.48), (0.0, 0.0), (-0.48, 0.48), (0.48, 0.48)],
    6: [(-0.46, -0.50), (0.46, -0.50), (-0.46, 0.0), (0.46, 0.0), (-0.46, 0.50), (0.46, 0.50)],
}

# (face_value, normal, tangent_u, tangent_v)
_FACE_BASIS = [
    (1, (0, 0, 1), (1, 0, 0), (0, 1, 0)),
    (6, (0, 0, -1), (1, 0, 0), (0, -1, 0)),
    (2, (1, 0, 0), (0, 1, 0), (0, 0, 1)),
    (5, (-1, 0, 0), (0, -1, 0), (0, 0, 1)),
    (3, (0, 1, 0), (-1, 0, 0), (0, 0, 1)),
    (4, (0, -1, 0), (1, 0, 0), (0, 0, 1)),
]


def _hex_to_rgba(hx, fallback=(0.95, 0.96, 0.98, 1.0)):
    s = str(hx or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0, 1.0)
    except ValueError:
        return fallback


def _rgba_to_hex(col):
    r = max(0, min(255, int(round(float(col[0]) * 255.0))))
    g = max(0, min(255, int(round(float(col[1]) * 255.0))))
    b = max(0, min(255, int(round(float(col[2]) * 255.0))))
    return "#%02x%02x%02x" % (r, g, b)


def _get_or_create_collection(context):
    col = bpy.data.collections.get(DICE_COL_NAME)
    if col is None:
        col = bpy.data.collections.new(DICE_COL_NAME)
        context.scene.collection.children.link(col)
    # Bersihkan isi lama agar tidak menumpuk
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    return col


def _ensure_body_material(base_hex="#f2f5fb", metallic=0.08, roughness=0.32, emission_energy=0.0, image_path=""):
    mat = bpy.data.materials.get(BODY_MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(BODY_MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    col_rgba = _hex_to_rgba(base_hex)
    bsdf.inputs["Base Color"].default_value = col_rgba
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = col_rgba
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = float(emission_energy)

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.name = "LudoDice_ImageTex"
    tex_node.label = "Gambar Dadu (Opsional)"
    tex_node.location = (-260, 120)

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if image_path and os.path.isfile(image_path):
        img = bpy.data.images.load(image_path, check_existing=True)
        tex_node.image = img
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


def _ensure_pip_material(pip_hex="#12329e", pip_emission=0.0):
    mat = bpy.data.materials.get(PIP_MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(PIP_MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (360, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    col_rgba = _hex_to_rgba(pip_hex, (0.07, 0.20, 0.62, 1.0))
    bsdf.inputs["Base Color"].default_value = col_rgba
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Metallic"].default_value = 0.15
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = col_rgba
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = float(pip_emission)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _add_studio_lights(col):
    specs = [
        ("LudoDice_KeyLight", "AREA", (3.2, -3.2, 4.0), 180.0, (1.0, 0.98, 0.94)),
        ("LudoDice_FillLight", "AREA", (-3.2, -1.8, 2.2), 70.0, (0.78, 0.90, 1.0)),
        ("LudoDice_RimLight", "AREA", (0.0, 3.6, 3.0), 110.0, (1.0, 0.88, 0.72)),
    ]
    for name, ltype, loc, energy, color in specs:
        ldata = bpy.data.lights.new(name=name, type=ltype)
        ldata.energy = energy
        ldata.color = color
        if hasattr(ldata, "size"):
            ldata.size = 2.4
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        direction = Vector((0.0, 0.0, 0.75)) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        col.objects.link(lobj)


def _detect_atlas_3x2(image_path):
    """Deteksi apakah gambar dadu berformat UV Atlas 3x2 (rasio ~1.5, mis. 768x512)."""
    if not image_path or not os.path.isfile(image_path):
        return False
    try:
        img = bpy.data.images.load(image_path, check_existing=True)
        w, h = img.size[0], img.size[1]
        if w > 0 and h > 0:
            return (float(w) / float(h)) >= 1.35
    except Exception:
        pass
    return False


def _apply_uv_atlas_3x2(mesh):
    """Petakan UV kubus dadu ke grid Atlas 3x2 (baris atas 1-3, baris bawah 4-6) 1:1 Godot LudoBoardBuilder."""
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    # Mapping normal dominan ke cell (col, row_from_bottom) di atlas 3x2:
    # Sisi 1 (+Z): col 0, top (row 1); Sisi 2 (+Y): col 1, top; Sisi 3 (+X): col 2, top
    # Sisi 4 (-X): col 0, bot (row 0); Sisi 5 (-Y): col 1, bot; Sisi 6 (-Z): col 2, bot
    face_cells = [
        (Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0)), 0, 1),   # 1
        (Vector((0, 1, 0)), Vector((-1, 0, 0)), Vector((0, 0, 1)), 1, 1),  # 2
        (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), 2, 1),   # 3
        (Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1)), 0, 0), # 4
        (Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), 1, 0),  # 5
        (Vector((0, 0, -1)), Vector((1, 0, 0)), Vector((0, -1, 0)), 2, 0), # 6
    ]
    cw, ch = 1.0 / 3.0, 0.5
    pad = 0.012
    for poly in mesh.polygons:
        if poly.material_index != 0:
            continue
        n = poly.normal
        best = max(face_cells, key=lambda fc: n.dot(fc[0]))
        _fn, tu, tv, col, row = best
        u0, v0 = col * cw + pad, row * ch + pad
        us, vs = cw - 2.0 * pad, ch - 2.0 * pad
        for li in poly.loop_indices:
            vco = mesh.vertices[mesh.loops[li].vertex_index].co - Vector((0.0, 0.0, 0.75))
            lu = max(0.0, min(1.0, (vco.dot(tu) / 1.5) + 0.5))
            lv = max(0.0, min(1.0, (vco.dot(tv) / 1.5) + 0.5))
            uv_layer.data[li].uv = (u0 + lu * us, v0 + lv * vs)


def build_dice_master_template(
    context,
    base_hex="#f2f5fb",
    pip_hex="#12329e",
    metallic=0.08,
    roughness=0.32,
    emission_energy=0.0,
    pip_emission=0.0,
    image_path="",
    show_pips=True,
    uv_atlas_3x2=None,
    base_color=None,
    pip_color=None,
    emission=None,
):
    """Bangun Master Template Dadu 3D 1:1 Godot (kubus rounded 1.5m + pip 6 sisi + UV Atlas 3x2 + 2 material)."""
    if base_color is not None:
        base_hex = base_color
    if pip_color is not None:
        pip_hex = pip_color
    if emission is not None:
        emission_energy = emission
    if uv_atlas_3x2 is None:
        uv_atlas_3x2 = _detect_atlas_3x2(image_path)

    col = _get_or_create_collection(context)

    body_mat = _ensure_body_material(base_hex, metallic, roughness, emission_energy, image_path)
    pip_mat = _ensure_pip_material(pip_hex, pip_emission)

    # 1. Badan kubus rounded 1:1 Godot (ukuran 1.5, bevel 0.24)
    mesh = bpy.data.meshes.new(DICE_OBJ_NAME + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.5)
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges) + list(bm.verts),
        offset=0.22,
        segments=3,
        profile=0.5,
        affect="EDGES",
        clamp_overlap=True,
    )
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # 2. Pip 3D timbul halus di 6 sisi (material slot 1 = LudoDice_PipMat) — hanya jika show_pips aktif & bukan atlas
    if show_pips and not uv_atlas_3x2:
        half = 0.752
        pip_radius = 0.125
        pip_depth = 0.025
        for face_val, nrm, tu, tv in _FACE_BASIS:
            nrm, tu, tv = Vector(nrm), Vector(tu), Vector(tv)
            for pu, pv in _PIP_LAYOUT[face_val]:
                center = nrm * half + tu * (pu * 0.62) + tv * (pv * 0.62)
                ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=pip_radius)
                for v in ret["verts"]:
                    # Pipihkan sepanjang normal agar tampak seperti dot dadu premium
                    local_n = v.co.dot(nrm)
                    v.co = v.co - nrm * (local_n * (1.0 - pip_depth / pip_radius)) + center
                for v in ret["verts"]:
                    for lf in v.link_faces:
                        lf.material_index = 1
                        lf.smooth = True

    # Posisikan dasar dadu di z = 0
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0.0, 0.0, 0.75)))
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(body_mat)
    mesh.materials.append(pip_mat)

    obj = bpy.data.objects.new(DICE_OBJ_NAME, mesh)
    col.objects.link(obj)

    # Auto-UV: gunakan Atlas 3x2 (6 sisi berbeda) atau Cube Project (1 gambar semua sisi)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    context.view_layer.objects.active = obj
    if uv_atlas_3x2:
        _apply_uv_atlas_3x2(mesh)
    else:
        try:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.cube_project(cube_size=1.5)
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            if context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

    _add_studio_lights(col)
    return obj


def _find_dice_body_and_pip_mats(context):
    obj = bpy.data.objects.get(DICE_OBJ_NAME) or context.active_object
    body_mat = None
    pip_mat = None
    if obj and obj.type == "MESH" and obj.data.materials:
        body_mat = obj.data.materials[0]
        if len(obj.data.materials) > 1:
            pip_mat = obj.data.materials[1]
    if body_mat is None:
        body_mat = bpy.data.materials.get(BODY_MAT_NAME)
    if pip_mat is None:
        pip_mat = bpy.data.materials.get(PIP_MAT_NAME)
    return obj, body_mat, pip_mat


def _find_upstream_image(socket, visited=None):
    """Telusuri node tree secara rekursif (termasuk Node Group BlenderKit) untuk mencari TEX_IMAGE."""
    if socket is None or not getattr(socket, "is_linked", False):
        return None
    if visited is None:
        visited = set()
    for link in socket.links:
        node = link.from_node
        if node is None or id(node) in visited:
            continue
        visited.add(id(node))
        if node.type == "TEX_IMAGE" and getattr(node, "image", None) is not None:
            return node.image
        if node.type == "GROUP" and getattr(node, "node_tree", None) is not None:
            for gn in node.node_tree.nodes:
                if gn.type == "TEX_IMAGE" and getattr(gn, "image", None) is not None:
                    return gn.image
        for inp in getattr(node, "inputs", ()):
            found = _find_upstream_image(inp, visited)
            if found is not None:
                return found
    return None


def _bake_material_to_png(context, mat, out_path, size=512, emit_only=False):
    """Auto-bake material prosedural / BlenderKit menjadi tekstur PNG 512x512 siap pakai di Godot."""
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return False

    scene = context.scene
    prev_engine = scene.render.engine
    prev_active = context.view_layer.objects.active
    prev_selected = [o for o in context.selected_objects]
    prev_mode = context.mode

    nt = mat.node_tree
    prev_active_node = nt.nodes.active
    bake_img = None
    bake_node = None
    plane_obj = None
    plane_mesh = None

    try:
        if prev_mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        # Buat plane 1x1 sementara ber-UV penuh agar tekstur tileable/prosedural BlenderKit ter-bake rata
        plane_mesh = bpy.data.meshes.new("__LudoDiceBakeMesh__")
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.75)
        bm.to_mesh(plane_mesh)
        bm.free()

        uv_layer = plane_mesh.uv_layers.new(name="UVMap")
        for poly in plane_mesh.polygons:
            for li in poly.loop_indices:
                co = plane_mesh.vertices[plane_mesh.loops[li].vertex_index].co
                uv_layer.data[li].uv = ((co.x / 1.5) + 0.5, (co.y / 1.5) + 0.5)

        plane_mesh.materials.append(mat)
        plane_obj = bpy.data.objects.new("__LudoDiceBakePlane__", plane_mesh)
        scene.collection.objects.link(plane_obj)

        bpy.ops.object.select_all(action="DESELECT")
        plane_obj.select_set(True)
        context.view_layer.objects.active = plane_obj

        bake_img = bpy.data.images.new(name="__LudoDiceBakeImg__", width=size, height=size, alpha=False)
        bake_node = nt.nodes.new("ShaderNodeTexImage")
        bake_node.name = "__LudoDiceBakeTarget__"
        bake_node.image = bake_img
        bake_node.select = True
        nt.nodes.active = bake_node

        scene.render.engine = "CYCLES"
        if hasattr(scene, "cycles"):
            scene.cycles.device = "CPU"
            scene.cycles.samples = 16
            if hasattr(scene.cycles, "use_denoising"):
                scene.cycles.use_denoising = False

        if emit_only:
            bpy.ops.object.bake(type="EMIT", use_clear=True, margin=4)
        else:
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_clear=True, margin=4)

        bake_img.filepath_raw = out_path
        bake_img.file_format = "PNG"
        bake_img.save()
        return os.path.isfile(out_path) and os.path.getsize(out_path) > 64
    except Exception:
        return False
    finally:
        try:
            if bake_node is not None and bake_node.name in nt.nodes:
                nt.nodes.remove(bake_node)
            if prev_active_node is not None and prev_active_node.name in nt.nodes:
                nt.nodes.active = prev_active_node
        except Exception:
            pass
        try:
            if plane_obj is not None:
                bpy.data.objects.remove(plane_obj, do_unlink=True)
            if plane_mesh is not None:
                bpy.data.meshes.remove(plane_mesh, do_unlink=True)
            if bake_img is not None:
                bpy.data.images.remove(bake_img, do_unlink=True)
        except Exception:
            pass
        try:
            scene.render.engine = prev_engine
            bpy.ops.object.select_all(action="DESELECT")
            for o in prev_selected:
                if o and o.name in bpy.data.objects:
                    o.select_set(True)
            if prev_active and prev_active.name in bpy.data.objects:
                context.view_layer.objects.active = prev_active
        except Exception:
            pass


def _read_bsdf_props(mat):
    out = {
        "color": "#f2f5fb",
        "metallic": 0.08,
        "roughness": 0.32,
        "emission": 0.0,
        "image": None,
        "upstream_image": None,
        "needs_bake": False,
        "emit_only": False,
    }
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return out
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        out["color"] = _rgba_to_hex(bsdf.inputs["Base Color"].default_value)
        out["metallic"] = round(float(bsdf.inputs["Metallic"].default_value), 3)
        out["roughness"] = round(float(bsdf.inputs["Roughness"].default_value), 3)
        if "Emission Strength" in bsdf.inputs:
            out["emission"] = round(float(bsdf.inputs["Emission Strength"].default_value), 3)
        bc_inp = bsdf.inputs["Base Color"]
        if bc_inp.is_linked:
            src = bc_inp.links[0].from_node
            if src.type == "TEX_IMAGE" and src.image is not None:
                out["image"] = src.image
            else:
                # Node campuran / ColorRamp / Mix / Prosedural / BlenderKit Node Group -> perlu Auto-Bake!
                out["needs_bake"] = True
                out["upstream_image"] = _find_upstream_image(bc_inp)
    else:
        # Material tanpa Principled BSDF langsung (mis. BlenderKit Node Group / Mix Shader / Emission)
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        surf_inp = out_node.inputs.get("Surface") if out_node else None
        if surf_inp and surf_inp.is_linked:
            src = surf_inp.links[0].from_node
            out["needs_bake"] = True
            out["emit_only"] = (src.type == "EMISSION")
            out["upstream_image"] = _find_upstream_image(surf_inp)
    return out


def _save_image_to_png(img, out_path):
    src_fp = bpy.path.abspath(img.filepath) if img.filepath else ""
    if src_fp and os.path.isfile(src_fp) and src_fp.lower().endswith(".png"):
        shutil.copyfile(src_fp, out_path)
    else:
        img.filepath_raw = out_path
        img.file_format = "PNG"
        img.save()


def export_dice_from_scene(context, dice_id, dice_title="", show_pips=True):
    """Export dadu dari Master Template ke exports/dice/<id>.png (gambar / auto-bake BlenderKit) atau <id>.json."""
    did = naming.sanitize_id(dice_id)
    if not did:
        raise ValueError("ID dadu wajib diisi (huruf kecil/angka/underscore).")

    obj, body_mat, pip_mat = _find_dice_body_and_pip_mats(context)
    if obj is None:
        raise ValueError("Master Template Dadu belum ada. Klik 'Buat Master Template Dadu' dulu.")

    body_info = _read_bsdf_props(body_mat)
    pip_info = _read_bsdf_props(pip_mat)

    out_dir = os.path.join(common.export_root(context), "dice")
    os.makedirs(out_dir, exist_ok=True)
    title = (dice_title or "").strip() or did.replace("_", " ").title()

    # 1) Jika memakai Image Texture langsung pada BodyMat -> export PNG langsung
    if body_info["image"] is not None:
        out_path = os.path.join(out_dir, did + ".png")
        _save_image_to_png(body_info["image"], out_path)
        return out_path, "image", title

    # 2) Jika memakai material BlenderKit / Prosedural / Node Group -> Auto-Bake 512x512 PNG!
    if body_info["needs_bake"]:
        out_path = os.path.join(out_dir, did + ".png")
        if _bake_material_to_png(context, body_mat, out_path, size=512, emit_only=body_info["emit_only"]):
            return out_path, "baked_png", title
        if body_info["upstream_image"] is not None:
            _save_image_to_png(body_info["upstream_image"], out_path)
            return out_path, "image", title

    # 3) Jika mode material/warna standar -> export JSON config dadu 1:1 LudoCatalog
    payload = {
        "id": did,
        "title": title,
        "base_color": body_info["color"],
        "pip_color": pip_info["color"] if pip_mat else "#12329e",
        "roughness": body_info["roughness"],
        "metallic": body_info["metallic"],
        "emission_energy": body_info["emission"],
        "pip_emission": pip_info["emission"] if pip_mat else 0.0,
        "show_pips": bool(show_pips),
    }
    out_path = os.path.join(out_dir, did + ".json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return out_path, "json", title


class LUDO3D_OT_create_dice_template(bpy.types.Operator):
    bl_idname = "ludo3d.create_dice_template"
    bl_label = "Buat Master Template Dadu 3D"
    bl_description = "Buat kubus dadu rounded 1:1 Godot dengan 2 material (Body + Pip) & lighting studio siap edit"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        obj = build_dice_master_template(context)
        common.store_report(context, [
            ("OK", "Master Template Dadu dibuat: " + obj.name),
            ("INFO", "Ganti gambar via 'Ganti Gambar Dadu' atau ubah warna/metallic/glow di Shader Editor (LudoDice_BodyMat & LudoDice_PipMat)."),
        ])
        self.report({"INFO"}, "Master Template Dadu siap! Tinggal ganti gambar atau material.")
        return {"FINISHED"}


class LUDO3D_OT_apply_dice_image(bpy.types.Operator):
    bl_idname = "ludo3d.apply_dice_image"
    bl_label = "Ganti Gambar Tekstur Dadu"
    bl_description = "Pilih gambar PNG/JPG/WEBP untuk langsung ditempel ke Master Template Dadu"
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.png;*.jpg;*.jpeg;*.webp", options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        fp = bpy.path.abspath(self.filepath)
        if not fp or not os.path.isfile(fp):
            self.report({"ERROR"}, "File gambar tidak ditemukan.")
            return {"CANCELLED"}
        is_atlas = _detect_atlas_3x2(fp)
        mat = bpy.data.materials.get(BODY_MAT_NAME)
        if mat is None or is_atlas:
            build_dice_master_template(
                context,
                image_path=fp,
                show_pips=not is_atlas,
                uv_atlas_3x2=is_atlas,
            )
            context.scene.ludo3d.dice_show_pips = not is_atlas
        else:
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            tex = nt.nodes.get("LudoDice_ImageTex") or next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
            if tex is None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.name = "LudoDice_ImageTex"
                tex.location = (-260, 120)
            tex.image = bpy.data.images.load(fp, check_existing=True)
            if bsdf:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        mode_lbl = "UV Atlas 3x2 (6 sisi)" if is_atlas else "Tekstur Kubus"
        common.store_report(context, [("OK", "Gambar dadu (%s) diterapkan: %s" % (mode_lbl, os.path.basename(fp)))])
        self.report({"INFO"}, "Gambar dadu diterapkan (%s)!" % mode_lbl)
        return {"FINISHED"}


class LUDO3D_OT_clear_dice_image(bpy.types.Operator):
    bl_idname = "ludo3d.clear_dice_image"
    bl_label = "Pakai Mode Warna/Material"
    bl_description = "Lepas gambar tekstur agar dadu memakai warna, metallic, roughness & glow dari material"

    def execute(self, context):
        mat = bpy.data.materials.get(BODY_MAT_NAME)
        if mat and mat.use_nodes and mat.node_tree:
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and bsdf.inputs["Base Color"].is_linked:
                for lk in list(bsdf.inputs["Base Color"].links):
                    nt.links.remove(lk)
        self.report({"INFO"}, "Dadu kembali ke mode Material/Warna.")
        return {"FINISHED"}


class LUDO3D_OT_export_dice(bpy.types.Operator):
    bl_idname = "ludo3d.export_dice"
    bl_label = "Export Dadu DLC (.json / .png)"
    bl_description = "Export Master Template Dadu ke exports/dice/ siap publish"

    def execute(self, context):
        s = context.scene.ludo3d
        try:
            out_path, mode, title = export_dice_from_scene(context, s.dice_id, s.dice_title, s.dice_show_pips)
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        s.dlc_kind = "dice"
        s.dlc_id = naming.sanitize_id(s.dice_id)
        s.dlc_title = title
        s.dlc_file_path = out_path
        common.store_report(context, [("OK", "Dadu (%s) di-export: %s" % (mode, out_path))])
        self.report({"INFO"}, "Export dadu sukses: " + os.path.basename(out_path))
        return {"FINISHED"}


class LUDO3D_OT_publish_dice(bpy.types.Operator):
    bl_idname = "ludo3d.publish_dice"
    bl_label = "Publish 1-Klik Dadu ke Game"
    bl_description = "Export dadu + auto-render thumbnail 3D transparan 256x256 + publish live ke 3D Ludo!"

    def execute(self, context):
        s = context.scene.ludo3d
        try:
            out_path, mode, title = export_dice_from_scene(context, s.dice_id, s.dice_title, s.dice_show_pips)
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        did = naming.sanitize_id(s.dice_id)
        s.dlc_kind = "dice"
        s.dlc_id = did
        s.dlc_title = title
        s.dlc_file_path = out_path

        # Pastikan LudoDice_Master terpilih agar thumbnail ter-frame pas
        dice_obj = bpy.data.objects.get(DICE_OBJ_NAME)
        if dice_obj:
            bpy.ops.object.select_all(action="DESELECT")
            dice_obj.select_set(True)
            context.view_layer.objects.active = dice_obj

        studio_url = preferences.resolve_studio_url(context)
        studio_pin = preferences.resolve_studio_pin(context)
        admin_key = preferences.resolve_admin_key(context)
        meta = {
            "id": did,
            "title": title,
            "description": (s.dlc_description or "").strip() or ("Skin dadu 3D " + title),
            "version": int(s.dlc_version),
            "unlock_type": s.dlc_unlock_type,
            "cost_vp": int(s.dlc_cost_vp) if s.dlc_unlock_type == "shop" else 0,
            "qa_status": getattr(s, "dlc_qa_status", "review") or "review",
            "required": "true" if s.dlc_required else "false",
            "active": "true",
        }
        with tempfile.TemporaryDirectory() as td:
            thumb_png = op_dlc.render_auto_thumbnail(
                context, os.path.join(td, did + ".png"), width=256, height=256, transparent=True
            )
            try:
                res = dlc_client.publish_via_studio_api(
                    studio_url, studio_pin, "dice", meta, out_path,
                    thumb_path=thumb_png, admin_key=admin_key,
                )
            except Exception as exc:
                common.store_report(context, [("FAIL", str(exc))])
                self.report({"ERROR"}, str(exc))
                return {"CANCELLED"}

        rep = [
            ("OK", "Dadu LIVE di Game! %s v%s (%s)" % (res.get("id", did), res.get("version", s.dlc_version), mode)),
            ("INFO", "URL: " + str(res.get("url", ""))),
        ]
        if res.get("thumb_url"):
            rep.append(("OK", "Thumbnail 3D otomatis terpasang!"))
        common.store_report(context, rep)
        self.report({"INFO"}, "Dadu %s berhasil dipublikasikan!" % did)
        return {"FINISHED"}


CLASSES = (
    LUDO3D_OT_create_dice_template,
    LUDO3D_OT_apply_dice_image,
    LUDO3D_OT_clear_dice_image,
    LUDO3D_OT_export_dice,
    LUDO3D_OT_publish_dice,
)
