# PLAN — Blender Addons untuk 3D Ludo (DLC + GLB Map/Karakter)

Folder: `~/blender-addons`
Target game: `~/3d-ludo` (Godot 4.5, `id.nufat.ludo3d`, GAME_ID `ludo3d`)
Addon utama: `ludo3d_dlc_tools/` (satu addon Blender, beberapa panel)

---

## 1. Tujuan
Membuat addon Blender agar aset game 3D Ludo bisa dibuat/diedit di Blender lalu diekspor langsung dalam format yang diterima game:

1. **Karakter/Pion (.glb)** — rapikan pivot, skala, hadap, material slot tim, batas poligon.
2. **Map/Papan (.glb + JSON map)** — dekorasi papan, palet warna, export ke `maps/<id>.json`.
3. **DLC package** — bungkus hasil export + thumbnail + manifest (sha256, version, kind) siap dipublish ke `/api/dlc`.

> Catatan lingkungan: Blender tidak jalan di Termux. Addon ditulis & di-test di Termux (syntax + logic headless via trimesh/pygltflib), lalu di-zip dan dipasang di Blender desktop/PC. `bpy` hanya ada di Blender.

---

## 2. Standar Aset Game (dari `3d-ludo`)

### 2.1 Pion / Karakter (`tools/postprocess_glb.py`)
| Aturan | Nilai |
| :-- | :-- |
| Pivot | Dasar kaki `(0,0,0)` |
| Tinggi | ~1.8 unit |
| Arah hadap | +Z |
| Poligon | < 4000 tris |
| Ukuran file | < 300 KB (bila memungkinkan) |
| Material slot | `TeamPrimary`, `TeamAccent`, `TeamGlow` |

**Perilaku runtime game (`PawnCatalog.gd`) — ini yang menentukan, bukan angka di atas:**
- Pion DLC **diskalakan otomatis** ke tinggi ~1.40 (jejak maks 0.95, skala 0.5–1.3), jadi tinggi mentah 1.8 tidak wajib. Yang penting proporsi masuk jangkauan auto-fit dan pivot di kaki.
- Warna tim diterapkan lewat **nama material** (tanpa huruf besar/kecil): `TeamPrimary` (warna utama), `TeamAccent`/`DeepRed`/`Emerald`/`LavaOrange`/`RoseMask` (lebih gelap), `TeamGlow`/`NeonCyan`/`NeonMagenta` (menyala), `IceBlue`/`Crystal` (pucat). Minimal satu slot harus ada, idealnya `TeamPrimary`.
- File GLB harus berawalan magic `glTF`; sha256 di manifest dicek sebelum dipasang.

### 2.2 DLC kind yang dipakai `DlcManager.gd`
| kind | Lokasi di device | Format |
| :-- | :-- | :-- |
| `pawn` | `user://dlc/pawns/<id>.glb` | GLB |
| `map` | `user://dlc/maps/<id>.json` | JSON (diparse `MapLoader.gd`) |
| `ludo` | `user://dlc/ludo/<id>.json` | JSON papan ludo |
| `dice` / `flag` | `user://dlc/dice|flags/<id>.json/.img` | JSON atau gambar |
| `cosmetic` | `user://dlc/cosmetics/<id>.glb/.png/...` | GLB/gambar |
| `pck` | `user://dlc/pcks/<id>.pck` | Godot PCK |

Manifest tiap paket: `id`, `kind`, `version`, `url`, `thumb_url`, `sha256`. ID dibersihkan jadi `[a-z0-9_]`.

### 2.3 Format map JSON
Kunci palet (`MapLoader.PALETTE_KEYS`): `g1, g2, sand, rock, high, bed, road, roadedge, plaza, center, water, outer`. Divalidasi `MapLoader.validate()`.

---

## 3. Struktur Folder

```
~/blender-addons/
├── PLAN.md / TODO.md / README.md
├── ludo3d_dlc_tools/          # addon (zip folder ini untuk install)
│   ├── __init__.py            # bl_info, register/unregister
│   ├── preferences.py         # path project 3d-ludo, URL API, admin key (disimpan di prefs Blender, bukan di repo)
│   ├── operators/             # logika aksi (normalize, validate, export, package)
│   ├── panels/                # UI N-panel "Ludo3D"
│   └── utils/                 # glb_checks, naming, hashing, manifest
├── scripts/                   # tool headless Termux (validate_glb.py, make_manifest.py, build_zip.sh)
├── docs/                      # catatan standar aset + workflow
├── samples/                   # contoh .glb / .json untuk test
└── exports/                   # hasil export (di-.gitignore)
```

---

## 4. Fitur Addon (modul)

### Modul A — Pawn/Karakter Tools
- **Normalize Pawn:** pindahkan pivot ke kaki, skala ke tinggi 1.8, hadap +Z, apply transform.
- **Team Material Setup:** buat/rename slot `TeamPrimary/TeamAccent/TeamGlow`, pilih mesh→slot.
- **Budget Check:** hitung tris, jumlah material, ukuran estimasi; beri peringatan jika melewati batas.
- **Decimate Helper:** decimate bertingkat sampai di bawah target tris.
- **Export Pawn GLB:** export sesuai preset (Draco off, tanpa kamera/lampu, +Y up) ke `exports/pawns/<id>.glb`.

### Modul B — Map/Papan Tools
> **Temuan:** map di game bukan GLB. Map adalah **JSON prosedural** (`MapLoader.gd`: arena, bases, terrain, lakes, hills, roads, palette, environment, props berisi `parts`), dibangun saat runtime. GLB hanya dipakai untuk pion/kosmetik. Jadi "edit map" di Blender = editor data JSON (palet, posisi base, danau/bukit, prop) dengan pratinjau di viewport, ditambah opsional export GLB untuk props/dekor. Folder `3d-ludo/maps/` belum ada; contoh JSON ada di `~/crate-buddies/maps/`.
- **Import GLB Map** yang sudah ada dari `3d-ludo/assets` untuk diedit.
- **Palette Editor:** edit 12 warna palet map, tulis ke JSON.
- **Map JSON Export + Validate:** replikasi aturan `MapLoader.validate` agar error ketahuan sebelum masuk game.
- **Prop Marker:** empty bertanda (spawn, dekor, pos pion) yang dibaca jadi data JSON.
- **Export Map GLB** (dekor/environment).

### Modul C — DLC Packager
- Pilih kind + id + version, otomatis hitung `sha256`.
- Generate thumbnail (render viewport kecil).
- Tulis `manifest entry` JSON dan zip ke `exports/`.
- Opsional: kirim ke Admin Panel (`/api/dlc`) — **admin key hanya dari preferences/env, tidak pernah di-commit**.
- Validasi duplikat ID dan versi dengan katalog live `GET /api/dlc?game=ludo3d`.

### Modul D — Bridge ke Project
- Tombol "Copy to Project": salin GLB hasil export ke `~/3d-ludo/assets/pawns/` (aset bawaan) setelah konfirmasi.
- Jalankan `tools/postprocess_glb.py` sebagai langkah verifikasi tambahan bila tersedia.

---

## 5. Alur Kerja (Workflow)

```
Termux (edit kode addon)  →  zip addon  →  install di Blender PC
        ↓                                         ↓
 scripts/validate_glb.py  ←── export GLB/JSON ── Blender (panel Ludo3D)
        ↓
 make_manifest.py → DLC package → upload Admin Panel → game download otomatis
```

---

## 6. Fase Pengembangan

| Fase | Isi | Hasil |
| :-- | :-- | :-- |
| 0 | Setup folder, repo git, dokumentasi standar | Folder siap (SELESAI) |
| 1 | Tool headless Termux: validator GLB, manifest, sha256 | Bisa cek aset tanpa Blender (SELESAI) |
| 2 | Skeleton addon + preferences + panel kosong | Addon terpasang di Blender |
| 3 | Modul A (pawn) | Pion siap-game dari model mentah |
| 4 | Modul B (map) | Map JSON + GLB valid |
| 5 | Modul C (DLC packager) | Paket DLC + manifest otomatis |
| 6 | Modul D (bridge) + polish + docs | Rilis v0.1.0 |

---

## 7. Risiko & Keputusan
- **Blender tidak ada di Termux** → logika inti ditaruh di `utils/` tanpa ketergantungan `bpy` agar bisa dites di Termux; hanya `operators/` & `panels/` memakai `bpy`.
- **Kompatibilitas Godot GL Compatibility** → hindari material/shader kompleks, tekstur maksimal 1024px, tanpa ekstensi glTF eksotis.
- **Keamanan** → admin key & token tidak disimpan di file repo; baca dari preferences Blender atau environment variable.
- **Versi Blender target:** 4.2 LTS+ (format `blender_manifest.toml` / `bl_info` keduanya disiapkan).
