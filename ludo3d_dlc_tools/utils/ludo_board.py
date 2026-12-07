"""ludo_board.py — schema & validator papan 3D Ludo (kind: 'ludo', tanpa bpy).

Selaras 1:1 dengan ~/3d-ludo/modes/ludo/LudoBoardBuilder.gd dan 3D Ludo Studio Map Editor.
"""
import json
import re

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")
CENTER_STYLES = (
    "blackhole", "crown", "dragon_coil", "giant_mushroom", "ice_crystal",
    "karst_tower", "lantern_pavilion", "lollipop", "magic_crystal", "monas",
    "pagoda", "pearl_shell", "rumah_adat", "saung", "sky_tower", "stupa",
    "tesla_coil", "volcano",
)
YARD_DECOS = (
    "none", "coral_reef", "dunes", "fairy_lantern", "glow_mushroom",
    "ice_crystal", "jukung_boat", "karst_island", "lava_spire", "lollipop",
    "neon_pylon", "padi", "royal_pillar", "rumah_adat", "sakura_tree",
    "sky_tower", "stupa", "tesla_coil", "wizard_tower",
)
TILE_STYLES = (
    "default", "candy", "coral", "futuristic", "ice", "marble",
    "metallic", "root", "rune", "stone", "wood",
)
ELEVATION_STYLES = ("flat", "rolling", "pyramid")


def rgb_to_hex(rgb):
    """Konversi [r, g, b] (0..1) dari Blender color property ke '#rrggbb'."""
    vals = []
    for c in list(rgb)[:3]:
        v = max(0, min(255, int(round(float(c) * 255.0))))
        vals.append(v)
    while len(vals) < 3:
        vals.append(0)
    return "#%02x%02x%02x" % (vals[0], vals[1], vals[2])


def hex_to_rgb(hex_str, fallback=(0.5, 0.5, 0.5)):
    """Konversi '#rrggbb' ke tuple (r, g, b) dalam rentang 0..1."""
    s = str(hex_str or "").strip()
    if not HEX_RE.match(s):
        return fallback
    r = int(s[1:3], 16) / 255.0
    g = int(s[3:5], 16) / 255.0
    b = int(s[5:7], 16) / 255.0
    return (r, g, b)


def default_ludo_board(board_id="papan_baru", title="Papan Baru"):
    return {
        "id": board_id,
        "title": title,
        "board": {
            "frame_color": "#1a2848",
            "trim_color": "#28dcff",
            "tile_color": "#eef4ff",
            "tile_alt_color": "#d5e4fa",
            "center_color": "#1b3466",
            "crown_color": "#ffc824",
            "star_color": "#ffd84d",
            "tile_height": 0.24,
            "team_colors": ["#e84a5f", "#3b8ff2", "#33c470", "#f5c445"],
            "yard_elevation": 0.42,
            "home_step_rise": 0.05,
            "center_style": "blackhole",
            "yard_deco": "",
            "lounge_enabled": True,
        },
        "environment": {
            "sky_top": "#3a86e8",
            "sky_horizon": "#9ad6ff",
        },
        "rules": {
            "safe_stars": [0, 8, 13, 21, 26, 34, 39, 47],
        },
        "props": [],
    }


def check_ludo_board(obj):
    """Validasi dict papan Ludo 3D. Kembalikan list [(level, pesan)]."""
    if not isinstance(obj, dict):
        return [("FAIL", "JSON papan Ludo bukan objek")]
    res = []
    bid = str(obj.get("id", "")).strip()
    if not bid or not re.match(r"^[a-z0-9][a-z0-9_]{1,62}$", bid):
        res.append(("FAIL", "Field 'id' wajib huruf kecil/angka/underscore (min 2 karakter)"))

    board = obj.get("board")
    if not isinstance(board, dict):
        res.append(("FAIL", "Objek 'board' wajib ada"))
        return res

    tcols = board.get("team_colors")
    if not isinstance(tcols, list) or len(tcols) != 4:
        res.append(("FAIL", "board.team_colors harus berisi tepat 4 warna hex tim"))
    else:
        for i, c in enumerate(tcols):
            if not HEX_RE.match(str(c or "")):
                res.append(("WARN", "team_colors[%d] bukan hex valid (#rrggbb): %r" % (i, c)))

    for key in ("frame_color", "trim_color", "tile_color", "center_color"):
        val = board.get(key)
        if val is not None and not HEX_RE.match(str(val)):
            res.append(("WARN", "board.%s bukan hex valid: %r" % (key, val)))

    for num_key in ("yard_elevation", "home_step_rise"):
        val = board.get(num_key)
        if val is not None:
            try:
                f = float(val)
                if f < 0.0 or f > 3.0:
                    res.append(("WARN", "board.%s=%.2f di luar rentang wajar (0..3)" % (num_key, f)))
            except (TypeError, ValueError):
                res.append(("FAIL", "board.%s harus numerik" % num_key))

    props = obj.get("props")
    if props is not None and not isinstance(props, list):
        res.append(("FAIL", "Field 'props' harus berupa list"))

    if not any(lvl == "FAIL" for lvl, _ in res):
        res.insert(0, ("OK", "Papan Ludo '%s' lolos validasi LudoBoardBuilder" % (bid or "?")))
    return res


def check_ludo_board_text(text):
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as e:
        return [("FAIL", "JSON tidak valid: %s" % e)]
    return check_ludo_board(parsed)
