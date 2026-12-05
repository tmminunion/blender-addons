"""manifest.py — buat entry manifest DLC untuk /api/dlc (tanpa bpy).

Field yang dibaca DlcManager.gd: id, kind, version (int >= 1), url, thumb_url,
sha256, title, required (0/1), active (0/1).
"""
import os

try:
    from . import naming, hashing
except ImportError:  # dipanggil dari scripts/ tanpa paket
    import naming
    import hashing


def build_entry(file_path, kind, pkg_id, version=1, title=None, url="", thumb_url="",
                required=1, active=1):
    """Kembalikan (entry:dict, errors:list[str])."""
    errors = []
    kind = (kind or "").strip().lower()
    if kind not in naming.DLC_KINDS:
        errors.append("kind '%s' tidak dikenal (pilihan: %s)" % (kind, ", ".join(naming.DLC_KINDS)))
    clean = naming.sanitize_id(pkg_id)
    if not clean:
        errors.append("id kosong setelah sanitasi")
    elif clean != pkg_id:
        errors.append("id '%s' disanitasi menjadi '%s' (gunakan a-z, 0-9, _)" % (pkg_id, clean))
    try:
        version = int(version)
    except (TypeError, ValueError):
        version = 0
    if version < 1:
        errors.append("version harus integer >= 1")
    if not os.path.isfile(file_path):
        errors.append("file tidak ditemukan: %s" % file_path)
        return None, errors
    ext = os.path.splitext(file_path)[1].lower()
    allowed = naming.KIND_EXT.get(kind)
    if allowed and ext not in allowed:
        errors.append("ekstensi %s tidak cocok untuk kind '%s' (harus %s)" % (ext, kind, "/".join(allowed)))
    entry = {
        "id": clean,
        "kind": kind,
        "version": max(version, 1),
        "title": title or clean,
        "url": url,
        "thumb_url": thumb_url,
        "sha256": hashing.sha256_file(file_path),
        "required": int(required),
        "active": int(active),
    }
    return entry, errors
