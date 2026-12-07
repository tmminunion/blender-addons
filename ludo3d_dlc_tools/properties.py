"""Pengaturan per-scene (disimpan di .blend)."""
import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    StringProperty,
)

try:
    from .utils.naming import DLC_KINDS
    from .utils.ludo_board import CENTER_STYLES, YARD_DECOS, TILE_STYLES, ELEVATION_STYLES
except ImportError:
    DLC_KINDS = ("pawn", "ludo", "map")
    CENTER_STYLES = ("blackhole", "stupa", "rumah_adat", "lollipop", "sky_tower", "tesla_coil", "crown")
    YARD_DECOS = ("none", "stupa", "rumah_adat", "lollipop", "sky_tower", "tesla_coil", "royal_pillar", "neon_pylon")
    TILE_STYLES = ("default", "candy", "coral", "futuristic", "ice", "marble", "metallic", "root", "rune", "stone", "wood")
    ELEVATION_STYLES = ("flat", "rolling", "pyramid")

_KIND_ITEMS = [(k, k, "") for k in DLC_KINDS]
_CENTER_ITEMS = [(k, k.replace("_", " ").title(), "") for k in CENTER_STYLES]
_YARD_ITEMS = [(k, "Kosong" if k == "none" else k.replace("_", " ").title(), "") for k in YARD_DECOS]
_TILE_ITEMS = [(k, "Standar" if k == "default" else k.replace("_", " ").title(), "") for k in TILE_STYLES]
_ELEV_ITEMS = [
    ("flat", "Datar (Flat)", "Jalur datar standar"),
    ("rolling", "Bergelombang (Rolling)", "Jalur naik-turun lembut seperti bukit/ombak"),
    ("pyramid", "Piramida (Pyramid)", "Jalur menanjak menuju pusat papan"),
]
_QA_STATUS_ITEMS = [
    ("review", "Review (Siap QA)", "Masuk antrean QA preview sebelum tayang ke semua pemain"),
    ("published", "Published (Live)", "Langsung tayang ke semua pemain"),
    ("draft", "Draft", "Simpan sebagai draft internal"),
]
_LIB_TAB_ITEMS = [
    ("PAWNS", "Pion / Karakter", "Daftar pion .glb bawaan & DLC"),
    ("BOARDS", "Map / Papan", "Daftar papan 3D Ludo bawaan & DLC"),
]
_UNLOCK_ITEMS = [
    ("free", "Gratis (Free)", "Langsung terbuka untuk semua pemain"),
    ("shop", "Toko VP (Shop)", "Beli menggunakan VP di game"),
    ("rank", "Syarat Rank (RP)", "Terbuka saat mencapai minimal poin Rank"),
    ("mission", "Hadiah Misi", "Terbuka dari klaim misi"),
    ("battlepass", "Battle Pass", "Terbuka dari level Battle Pass"),
    ("timed", "Event Terbatas", "Terbuka selama jadwal event"),
]


class LUDO3D_PG_CatalogItem(bpy.types.PropertyGroup):
    """Satu item aset (pion atau papan) di katalog BlenderKit-style."""
    item_id: StringProperty(name="ID", default="")
    name: StringProperty(name="Nama", default="")
    source: StringProperty(name="Sumber", default="Built-in")
    url: StringProperty(name="URL", default="")
    subtitle: StringProperty(name="Info", default="")
    thumb: StringProperty(name="Thumbnail URL", default="")


class LUDO3D_PG_Settings(bpy.types.PropertyGroup):
    # Fase 6 (v0.4.0+): Katalog Aset (BlenderKit-style)
    lib_tab: EnumProperty(name="Tab Katalog", items=_LIB_TAB_ITEMS, default="PAWNS")
    lib_pawn_index: IntProperty(name="Indeks Pion", default=0)
    lib_board_index: IntProperty(name="Indeks Papan", default=0)
    lib_search: StringProperty(name="Cari", description="Filter nama / ID / sumber", default="")
    lib_page: IntProperty(name="Halaman Katalog", default=0, min=0)

    # Fase 3: Pion
    pawn_id: StringProperty(name="ID Pion", description="a-z, 0-9, _ (mis. juara_cyber)", default="")
    pawn_target_height: FloatProperty(
        name="Tinggi Target", description="Game menskalakan pion DLC ke ~1.40, jadi 1.4 paling aman",
        min=0.2, max=5.0, default=1.4, precision=2)
    pawn_rotate_z: FloatProperty(
        name="Putar Z (derajat)", description="Putar saat normalisasi. Pion harus menghadap -Y di Blender (= +Z di Godot)",
        min=-360.0, max=360.0, default=0.0)
    pawn_target_tris: IntProperty(name="Target Tris", min=200, max=100000, default=3900)
    last_report: StringProperty(name="Laporan", default="")

    # Fase 4: Map / Papan Ludo 3D (kind: "ludo")
    map_id: StringProperty(name="ID Papan", description="a-z, 0-9, _ (mis. pulau_senja)", default="papan_baru")
    map_title: StringProperty(name="Judul Papan", default="Papan Baru")
    map_center_style: EnumProperty(name="Monumen Tengah", items=_CENTER_ITEMS, default="blackhole")
    map_yard_deco: EnumProperty(name="Dekor Markas", items=_YARD_ITEMS, default="none")
    map_tile_style: EnumProperty(name="Gaya Ubin", items=_TILE_ITEMS, default="default")
    map_elevation_style: EnumProperty(name="Kontur Jalur", items=_ELEV_ITEMS, default="flat")
    map_elevation_amp: FloatProperty(
        name="Tinggi Kontur", description="Amplitudo naik-turun jalur (0.25-0.65 disarankan)",
        min=0.0, max=1.2, default=0.34, precision=2)
    map_yard_elevation: FloatProperty(name="Elevasi Markas", min=0.0, max=1.5, default=0.42, precision=2)
    map_home_step_rise: FloatProperty(name="Tinggi Tangga Home", min=0.0, max=0.5, default=0.14, precision=2)
    map_frame_color: FloatVectorProperty(name="Frame", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.10, 0.16, 0.28))
    map_trim_color: FloatVectorProperty(name="Trim Neon", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.16, 0.86, 1.0))
    map_tile_color: FloatVectorProperty(name="Ubin Utama", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.93, 0.96, 1.0))
    map_tile_alt_color: FloatVectorProperty(name="Ubin Alt", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.84, 0.89, 0.98))
    map_center_color: FloatVectorProperty(name="Tengah", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.11, 0.20, 0.40))
    map_sky_top: FloatVectorProperty(name="Langit Atas", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.23, 0.53, 0.91))
    map_sky_horizon: FloatVectorProperty(name="Horizon", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.60, 0.84, 1.0))
    map_team_0: FloatVectorProperty(name="Tim 1 (Merah)", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.91, 0.29, 0.37))
    map_team_1: FloatVectorProperty(name="Tim 2 (Biru)", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.23, 0.56, 0.95))
    map_team_2: FloatVectorProperty(name="Tim 3 (Hijau)", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.20, 0.77, 0.44))
    map_team_3: FloatVectorProperty(name="Tim 4 (Kuning)", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.96, 0.77, 0.27))

    # Master Template Dadu (v0.8.0)
    dice_id: StringProperty(name="ID Dadu", description="Slug unik skin dadu (mis. emerald_neon)", default="custom_dice")
    dice_title: StringProperty(name="Nama Dadu", description="Nama tampilan dadu di Shop & Profil", default="Dadu Custom")
    dice_show_pips: BoolProperty(name="Tampilkan Titik 1-6", default=True)

    # Fase 5: Paket DLC & Publish
    dlc_kind: EnumProperty(name="Kind", items=_KIND_ITEMS, default="pawn")
    dlc_id: StringProperty(name="ID Paket", default="")
    dlc_title: StringProperty(name="Judul di Game", default="")
    dlc_description: StringProperty(name="Deskripsi", default="")
    dlc_version: IntProperty(name="Versi", min=1, default=1)
    dlc_unlock_type: EnumProperty(name="Unlock", items=_UNLOCK_ITEMS, default="free")
    dlc_cost_vp: IntProperty(name="Harga VP", min=0, max=100000, default=0)
    dlc_qa_status: EnumProperty(name="Status QA", items=_QA_STATUS_ITEMS, default="review")
    dlc_required: BoolProperty(name="Wajib unduh saat startup", default=True)
    dlc_file_path: StringProperty(
        name="File Aset", description="Path .glb (pion) atau .json (papan ludo)", subtype="FILE_PATH", default="")
    dlc_public_url: StringProperty(
        name="URL Publik (opsional)", description="Hanya perlu jika publish langsung ke /api/dlc tanpa Web Studio", default="")

    confirm_overwrite: BoolProperty(name="Izinkan timpa file", default=False)

    # Fase F (v0.6.0 -> v0.9.0): Sinkronisasi 2 arah Satu Pintu dengan 3D Ludo Studio
    studio_tab: EnumProperty(
        name="Kategori Studio",
        items=[
            ("PAWNS", "Pion", "Tarik & remix pion .glb dari Studio"),
            ("MAPS", "Map", "Tarik & remix papan Ludo 3D 1:1 dari Studio"),
            ("DICE", "Dadu", "Tarik & remix skin dadu 3D dari Studio"),
            ("PREFABS", "Prefab", "Tarik prefab prop dari Studio"),
        ],
        default="PAWNS",
    )
    studio_pawn_index: IntProperty(name="Indeks Pion Studio", default=0)
    studio_map_index: IntProperty(name="Indeks Map Studio", default=0)
    studio_dice_index: IntProperty(name="Indeks Dadu Studio", default=0)
    studio_prefab_index: IntProperty(name="Indeks Prefab Studio", default=0)
    studio_auto_publish: BoolProperty(
        name="Publish otomatis ke Game (via Studio)",
        description="Jika aktif, Kirim ke Studio otomatis upload CDN & terbitkan ke Server DLC Game setelah lolos validasi",
        default=True,
    )
    studio_sync_report: StringProperty(name="Laporan Studio", default="")
