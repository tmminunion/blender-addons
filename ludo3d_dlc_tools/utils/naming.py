"""naming.py — sanitasi ID & nama file untuk DLC 3D Ludo (tanpa bpy)."""
import re

# Sama dengan DlcManager._safe_id / DlcPublisher.sanitizeId: hanya [a-z0-9_]
_BAD = re.compile(r"[^a-z0-9_]+")

DLC_KINDS = ("pawn", "map", "ludo", "track", "stadium", "dice", "flag", "bgm", "pck", "config", "cosmetic")

# kind -> ekstensi file yang diharapkan DlcManager
KIND_EXT = {
    "pawn": (".glb",),
    "map": (".json",),
    "ludo": (".json",),
    "track": (".json",),
    "stadium": (".json",),
    "dice": (".json", ".png", ".jpg", ".jpeg", ".webp"),
    "flag": (".json", ".png", ".jpg", ".jpeg", ".webp"),
    "bgm": (".ogg", ".mp3"),
    "pck": (".pck",),
    "config": (".json",),
    "cosmetic": (".glb", ".gltf", ".png", ".jpg", ".jpeg", ".webp", ".json"),
}


def sanitize_id(raw: str) -> str:
    s = _BAD.sub("_", str(raw or "").strip().lower())
    return s.strip("_")


def is_valid_id(raw: str) -> bool:
    return bool(raw) and raw == sanitize_id(raw)
