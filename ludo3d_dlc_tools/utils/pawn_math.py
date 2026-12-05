"""pawn_math.py — hitungan murni untuk normalisasi pion (tanpa bpy, bisa dites di Termux)."""

# Standar game: PawnCatalog.gd menskalakan pion DLC ke tinggi ~1.40
DEFAULT_TARGET_HEIGHT = 1.40


def compute_normalize(bmin, bmax, target_h=DEFAULT_TARGET_HEIGHT):
    """Dari bbox dunia Blender (Z atas) hitung skala & titik asal baru.

    Kembalikan (scale, center) dengan center = (cx, cy, z_dasar). Transformasi:
    p' = scale * (p - center), sehingga dasar di z=0 dan model terpusat di x,y.
    """
    h = bmax[2] - bmin[2]
    if h < 1e-6:
        raise ValueError("tinggi model nol (bounding box kosong)")
    if target_h <= 0:
        raise ValueError("tinggi target harus > 0")
    center = ((bmin[0] + bmax[0]) / 2.0, (bmin[1] + bmax[1]) / 2.0, bmin[2])
    return target_h / h, center


def blender_bbox_to_gltf(bmin, bmax):
    """Blender (x, y, z; Z atas) -> glTF (x, z, -y; Y atas), sesuai exporter export_yup=True."""
    return ((bmin[0], bmin[2], -bmax[1]), (bmax[0], bmax[2], -bmin[1]))


def decimate_ratio(tris, target):
    """Rasio Decimate (collapse) agar tris <= target; 1.0 bila sudah di bawah. Sedikit margin."""
    if tris <= 0 or tris <= target:
        return 1.0
    return max(0.02, min(1.0, target / float(tris) * 0.97))
