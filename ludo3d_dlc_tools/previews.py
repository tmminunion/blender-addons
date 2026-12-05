"""Thumbnail katalog untuk popup grid (bpy.utils.previews). Memuat dari cache lokal saja — tidak mengunduh."""
import threading

import bpy
import bpy.utils.previews

from .utils import asset_catalog

_pcoll = None
_prefetch_lock = threading.Lock()
_prefetching = False


def register():
    global _pcoll
    if _pcoll is None:
        _pcoll = bpy.utils.previews.new()


def unregister():
    global _pcoll
    if _pcoll is not None:
        bpy.utils.previews.remove(_pcoll)
        _pcoll = None


def icon_id(kind, item):
    """icon_id thumbnail item katalog, atau 0 bila belum terunduh / gagal dimuat."""
    if _pcoll is None or not item.thumb:
        return 0
    key = "%s:%s" % (kind, item.item_id)
    if key in _pcoll:
        return _pcoll[key].icon_id
    path = asset_catalog.cached_thumb_path(item.item_id, item.thumb)
    if not path:
        return 0
    try:
        return _pcoll.load(key, path, "IMAGE").icon_id
    except Exception:
        return 0


def start_prefetch(context):
    """Unduh semua thumbnail yang belum ada di thread latar (UI tidak terkunci)."""
    global _prefetching
    jobs = []
    for col in (context.scene.ludo3d_pawns, context.scene.ludo3d_boards):
        for it in col:
            if it.thumb:
                jobs.append((it.item_id, it.thumb))
    if not jobs:
        return False
    with _prefetch_lock:
        if _prefetching:
            return False
        _prefetching = True

    def _run():
        global _prefetching
        try:
            asset_catalog.prefetch_thumbs(jobs)
        finally:
            with _prefetch_lock:
                _prefetching = False

    threading.Thread(target=_run, daemon=True).start()
    return True


def is_prefetching():
    return _prefetching
