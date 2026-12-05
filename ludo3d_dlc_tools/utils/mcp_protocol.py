"""mcp_protocol.py — router MCP JSON-RPC 2.0 murni Python (tanpa bpy).

Mendukung Streamable HTTP MCP (initialize, notifications/initialized, ping, tools/list, tools/call).
"""
import json

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "ludo3d-blender-mcp", "version": "0.3.0"}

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
]


def _ok(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": str(message)}}


def check_auth(path, headers, expected_token):
    """Validasi token via path `/t/<token>/mcp` atau header `Authorization: Bearer <token>`."""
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
    # 2) Path /t/<token>/mcp
    clean_path = str(path or "").split("?", 1)[0].rstrip("/")
    if clean_path == "/t/" + tok + "/mcp":
        return True
    return False


def handle_jsonrpc(req_obj, tool_executor):
    """Proses satu pesan MCP JSON-RPC 2.0. Kembalikan dict respons atau None untuk notifikasi."""
    if not isinstance(req_obj, dict) or req_obj.get("jsonrpc") != "2.0":
        return _err(None, -32600, "Invalid Request: jsonrpc 2.0 diperlukan")

    method = req_obj.get("method")
    req_id = req_obj.get("id")
    params = req_obj.get("params") or {}

    # Notifikasi (tanpa id)
    if method and str(method).startswith("notifications/"):
        return None

    if method == "initialize":
        return _ok(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        })

    if method == "ping":
        return _ok(req_id, {})

    if method == "tools/list":
        return _ok(req_id, {"tools": TOOL_DEFINITIONS})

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
