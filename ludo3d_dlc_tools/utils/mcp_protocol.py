"""mcp_protocol.py — router MCP JSON-RPC 2.0 murni Python (tanpa bpy).

Mendukung Streamable HTTP MCP (2025-03-26, 2025-06-18 & 2024-11-05):
initialize, notifications/*, ping, tools/list, tools/call, resources/list, prompts/list.
"""
import json
from urllib.parse import parse_qs, urlsplit

DEFAULT_PROTOCOL_VERSION = "2025-03-26"
SUPPORTED_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "ludo3d-blender-mcp", "version": "0.8.0"}

TOOL_DEFINITIONS = [
    {
        "name": "blender_scene_info",
        "description": "Lihat ringkasan scene Blender aktif: daftar objek, mesh terpilih, jumlah tris, material, dan bounding box.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "blender_run_python",
        "description": "Jalankan kode Python di main thread Blender (bpy, bmesh, mathutils tersedia). Set variabel `result` untuk mengembalikan nilai.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Kode Python yang dijalankan di Blender"},
            },
            "required": ["code"],
        },
    },
    {
        "name": "blender_viewport_snapshot",
        "description": "Render preview PNG cepat dari scene Blender aktif agar model 3D bisa dilihat secara visual.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "default": 512},
                "height": {"type": "integer", "default": 512},
            },
        },
    },
    {
        "name": "blender_ludo_normalize_pawn",
        "description": "Normalisasi mesh pion terpilih sesuai standar 3D Ludo (dasar z=0, terpusat, tinggi target 1.4) dan opsional set peran material tim.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_height": {"type": "number", "default": 1.4},
                "rotate_z": {"type": "number", "default": 0.0},
                "team_role": {"type": "string", "enum": ["NONE", "PRIMARY", "ACCENT", "GLOW"], "default": "NONE"},
            },
        },
    },
    {
        "name": "blender_ludo_check_and_decimate",
        "description": "Cek anggaran poligon/material pion terpilih; jika auto_decimate=true dan tris melebihi target, otomatis decimate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_tris": {"type": "integer", "default": 3900},
                "auto_decimate": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "blender_ludo_export_pawn",
        "description": "Export mesh pion terpilih ke file .glb tervalidasi di folder export addon.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "pawn_id": {"type": "string", "description": "ID pion (a-z, 0-9, _)"},
                "overwrite": {"type": "boolean", "default": True},
            },
            "required": ["pawn_id"],
        },
    },
    {
        "name": "blender_ludo_export_and_publish",
        "description": "Export pion (.glb) atau papan Ludo (.json) lalu 1-klik publish ke game 3D Ludo melalui Web Studio Next.js.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["pawn", "ludo"], "default": "pawn"},
                "id": {"type": "string", "description": "ID DLC (a-z, 0-9, _)"},
                "title": {"type": "string", "description": "Judul tampilan di game"},
                "description": {"type": "string", "default": ""},
                "version": {"type": "integer", "default": 0, "description": "0 = naik otomatis dari katalog live"},
                "unlock_type": {"type": "string", "enum": ["free", "shop", "mission", "battlepass", "timed"], "default": "free"},
                "cost_vp": {"type": "integer", "default": 0},
            },
            "required": ["id"],
        },
    },
    {
        "name": "blender_ludo_create_dice_template",
        "description": "Buat Master Template Dadu 3D Ludo (kubus rounded 1:1 Godot + pip 6 sisi + 2 material siap edit gambar/warna).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_color": {"type": "string", "description": "Warna dasar dadu hex, mis. #12284c"},
                "pip_color": {"type": "string", "description": "Warna titik 1-6 hex, mis. #ffd84d"},
                "metallic": {"type": "number", "description": "Metallic 0.0 - 1.0"},
                "roughness": {"type": "number", "description": "Roughness 0.0 - 1.0"},
                "emission_energy": {"type": "number", "description": "Glow badan dadu (0.0 - 2.0)"},
                "pip_emission": {"type": "number", "description": "Glow titik 1-6 (0.0 - 2.0)"},
                "image_path": {"type": "string", "description": "Path lokal gambar PNG/JPG opsional untuk ditempel ke dadu"},
            },
        },
    },
    {
        "name": "blender_ludo_publish_dice",
        "description": "Export Master Template Dadu (.json material atau .png tekstur) + auto-render thumbnail 3D transparan 256x256 + publish ke server DLC 3D Ludo.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "ID unik skin dadu (mis. emerald_neon)"},
                "title": {"type": "string", "description": "Nama tampilan dadu di game"},
                "unlock_type": {"type": "string", "enum": ["free", "shop", "battlepass", "mission", "timed", "rank"]},
                "cost_vp": {"type": "integer"},
                "show_pips": {"type": "boolean"},
            },
            "required": ["id"],
        },
    },
]


def _ok(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": str(message)}}


def check_auth(path, headers, expected_token):
    """Validasi token via `/t/<token>/mcp`, header `Authorization: Bearer <token>`, atau `?token=<token>`."""
    tok = str(expected_token or "").strip()
    if not tok:
        return True  # Mode lokal tanpa token
    # 1) Header Bearer
    auth_hdr = ""
    for k, v in (headers or {}).items():
        if k.lower() == "authorization":
            auth_hdr = str(v).strip()
            break
    if auth_hdr.lower().startswith("bearer ") and auth_hdr[7:].strip() == tok:
        return True
    # 2) Path /t/<token>/mcp (atau /t/<token>)
    parts = urlsplit(str(path or ""))
    clean_path = parts.path.rstrip("/")
    if clean_path in ("/t/" + tok + "/mcp", "/t/" + tok):
        return True
    # 3) Query ?token=<token>
    qs = parse_qs(parts.query)
    if tok in qs.get("token", []):
        return True
    return False


def handle_jsonrpc(req_obj, tool_executor):
    """Proses pesan MCP JSON-RPC 2.0 (objek tunggal atau batch array). Kembalikan dict/list atau None."""
    if isinstance(req_obj, list):
        out = []
        for item in req_obj:
            r = handle_jsonrpc(item, tool_executor)
            if r is not None:
                out.append(r)
        return out if out else None

    if not isinstance(req_obj, dict) or req_obj.get("jsonrpc") != "2.0":
        return _err(None, -32600, "Invalid Request: jsonrpc 2.0 diperlukan")

    method = req_obj.get("method")
    req_id = req_obj.get("id")
    params = req_obj.get("params") or {}

    # Notifikasi (tanpa id atau prefix notifications/)
    if req_id is None and (not method or str(method).startswith("notifications/")):
        return None
    if method and str(method).startswith("notifications/"):
        return None

    if method == "initialize":
        req_ver = str(params.get("protocolVersion") or "").strip()
        neg_ver = req_ver if req_ver in SUPPORTED_VERSIONS else DEFAULT_PROTOCOL_VERSION
        return _ok(req_id, {
            "protocolVersion": neg_ver,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        })

    if method == "ping":
        return _ok(req_id, {})

    if method == "tools/list":
        return _ok(req_id, {"tools": TOOL_DEFINITIONS})

    if method == "resources/list":
        return _ok(req_id, {"resources": []})

    if method == "resources/templates/list":
        return _ok(req_id, {"resourceTemplates": []})

    if method == "prompts/list":
        return _ok(req_id, {"prompts": []})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if not name:
            return _err(req_id, -32602, "Parameter 'name' wajib diisi")
        try:
            res = tool_executor(name, args)
            if isinstance(res, dict) and "content" in res:
                return _ok(req_id, res)
            text = res if isinstance(res, str) else json.dumps(res, indent=2, ensure_ascii=False)
            return _ok(req_id, {"content": [{"type": "text", "text": text}]})
        except Exception as exc:
            return _ok(req_id, {
                "isError": True,
                "content": [{"type": "text", "text": "Error tool %s: %s" % (name, exc)}],
            })

    return _err(req_id, -32601, "Method tidak dikenal: %s" % method)
