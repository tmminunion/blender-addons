# TODO — Blender Addons 3D Ludo

Legenda: `[x]` selesai · `[ ]` belum

## Fase 0 — Setup (Selesai)
- [x] Buat folder `~/blender-addons` + subfolder (`ludo3d_dlc_tools`, `scripts`, `docs`, `samples`, `exports`)
- [x] `git init` + `.gitignore`
- [x] Tulis `PLAN.md` dan `TODO.md`
- [ ] Tulis `README.md` (cara install addon + cara test headless)
- [x] Salin 3 sampel GLB dari `~/3d-ludo/assets/pawns` ke `samples/` untuk test
- [x] Salin contoh map JSON (`island.json`, dari `~/crate-buddies/maps`; `3d-ludo` belum punya folder `maps/`)

## Fase 1 — Tool Headless (Termux, tanpa Blender)
- [x] `scripts/validate_glb.py` — cek tris, ukuran, tinggi (simulasi auto-fit game), pivot, material tim; parser GLB murni stdlib
- [x] `scripts/validate_map_json.py` — port aturan `MapLoader.validate` (12 kunci palet, tipe data)
- [x] `scripts/make_manifest.py` — hitung `sha256`, sanitasi ID (`[a-z0-9_]`), cek ekstensi vs kind, tulis entry manifest
- [x] `scripts/build_zip.py` — zip addon ke `exports/` (layout Extension; `--legacy` untuk add-on lama; pakai `zipfile`)
- [x] `utils/` murni Python (tanpa `bpy`): `naming.py`, `hashing.py`, `manifest.py`, `glb_checks.py`, `map_checks.py`
- [x] Test semua `utils/` di Termux dengan sampel (35 pion bawaan: 0 FAIL; kasus rusak terdeteksi)
- [ ] Validasi kind lain: `ludo` / `dice` / `flag` / `track` / `stadium` JSON (aturan di `DlcManager.gd`)
- [ ] Cek hadap +Z otomatis (belum bisa dari bbox; butuh heuristik/preview)

## Fase 2 — Skeleton Addon
- [x] `__init__.py` dengan `bl_info` (Blender 4.2+), `register()` / `unregister()`
- [x] `blender_manifest.toml` untuk Extensions format (versi dicek sama dengan `bl_info` saat build)
- [x] `preferences.py`: path project `3d-ludo`, folder export, API base, admin key (env `LUDO3D_ADMIN_KEY` menang atas prefs)
- [x] N-panel "Ludo3D" di 3D Viewport dengan 4 sub-panel (Pawn, Map, DLC, Project) + operator `Cek Project 3d-ludo`
- [x] Cek syntax (`py_compile`) + `scripts/smoke_test_addon.py` (bpy palsu: import, register, unregister)
- [ ] **Uji di Blender asli** (install zip, panel muncul, tombol Cek Project jalan) — belum bisa dari Termux

## Fase 3 — Modul A: Pawn/Karakter
- [x] Operator **Normalize Pawn** (dasar z=0, terpusat, tinggi target default 1.4 sesuai auto-fit game, putar Z opsional, apply transform; tolak model ber-rig)
- [x] Operator **Set Peran Material** (slot aktif -> `TeamPrimary/TeamAccent/TeamGlow`)
- [x] Operator **Budget Check** (aturan sama dengan validator GLB lewat `check_info`) + laporan di panel
- [x] Operator **Decimate to Budget** (collapse, di-apply, ulang sampai 3x)
- [x] Operator **Export Pawn GLB** (ke `<export>/pawns/<id>.glb`, cek id & timpa file, validasi otomatis setelah export)
- [x] Hasil export divalidasi otomatis (`glb_checks.check_pawn`) dan laporan tampil di panel
- [ ] **Uji semua operator di Blender asli** (belum pernah dijalankan; hanya register + logika murni yang dites di Termux)
- [ ] Uji import GLB hasil export ke game (sync ke HP / load di Godot)
- [ ] Dukungan pion ber-rig (Armature) dan animasi
- [ ] Cek arah hadap (+Z Godot = -Y Blender) lewat preview/penanda arah

## Fase 4 — Modul B: Map/Papan
- [ ] Operator **Import Map GLB** dari project
- [ ] Palette Editor (12 warna) + simpan ke JSON
- [ ] Empty marker untuk spawn/dekor → konversi ke data JSON
- [ ] Operator **Export Map JSON** + validasi bawaan
- [ ] Operator **Export Map GLB** (dekor/environment)
- [ ] Uji map hasil export di game (`user://dlc/maps/`)

## Fase 5 — Modul C: DLC Packager
- [ ] Form: kind, id, version, nama, harga/unlock
- [ ] Render thumbnail otomatis (ukuran kecil)
- [ ] Hitung `sha256` + tulis manifest entry
- [ ] Zip paket ke `exports/`
- [ ] Ambil katalog live `GET /api/dlc?game=ludo3d` untuk cek duplikat ID/versi
- [ ] (Opsional) Upload ke Admin Panel — admin key dari preferences/env saja
- [ ] Dokumentasi flow publish

## Fase 6 — Modul D: Bridge & Rilis
- [ ] Tombol **Copy to Project** (`~/3d-ludo/assets/pawns/`) dengan konfirmasi overwrite
- [ ] Integrasi opsional `tools/postprocess_glb.py` sebagai verifikasi
- [ ] Tulis `docs/workflow.md` dan `docs/asset_standard.md`
- [ ] Test end-to-end: model mentah → addon → DLC → game
- [ ] Tag rilis `v0.1.0`

## Fase 7 — Katalog Visual ala BlenderKit (v0.7.0)
Tujuan: aset pion & papan tampil sebagai grid thumbnail besar di tengah layar, bukan list teks di sidebar.

### 7A — Popup grid di tengah (cara 1, native)
- [x] `asset_catalog.py`: fungsi `board_thumb_rel()` + field `thumb` per item — pion pakai `thumb_url` manifest, papan pakai `assets/ludo/bg_<id>.jpg`, DLC tanpa gambar -> placeholder
- [x] `asset_catalog.py`: `prefetch_thumbs()` di thread latar + cache `~/.cache/ludo3d_blender_assets`, gagal unduh tidak menggagalkan katalog
- [x] Muat thumbnail ke `bpy.utils.previews` (satu koleksi, dibersihkan saat `unregister`)
- [x] Properti baru: `lib_search`, `lib_page`, field `thumb` pada item katalog
- [x] Operator `ludo3d.open_catalog` (`invoke_props_dialog`, lebar 980px): tab Pion/Map, kolom cari, grid 5x3 kartu (`grid_flow` + `template_icon`), paginasi
- [x] Klik kartu -> import pion (`import_catalog_pawn`) atau muat template papan (`import_catalog_board`)
- [x] Tombol **Buka Katalog** di `LUDO3D_PT_library`; list teks lama tetap sebagai cadangan
- [x] Badge sumber (ikon core / DLC) dan rarity (di subtitle) pada kartu
- [x] Naikkan versi ke 0.7.0 di `__init__.py` + `blender_manifest.toml`
- [x] `py_compile` + `scripts/smoke_test_addon.py` (update bpy palsu untuk `previews`) + `scripts/test_utils.py`
- [ ] **Uji di Blender asli** (popup tampil, thumbnail muncul, import jalan) — belum bisa dari Termux
- [x] Update `README.md` dan zip baru `exports/ludo3d_dlc_tools_v0.7.0.zip` lewat `build_zip.py`

### 7B — Overlay modal ala BlenderKit asli (opsional, setelah 7A cocok)
- [ ] Operator modal + `gpu`/`blf` menggambar panel grid langsung di viewport
- [ ] Hover highlight, scroll mouse, filter/cari, tutup dengan Esc
- [ ] Klik atau drag aset ke scene
- [ ] Preview 3D papan 1:1 dari kartu
- [ ] Render otomatis thumbnail papan DLC yang belum punya gambar

## Fase 8 — Fix v0.9.1: Dadu UV Atlas 3×2, Sinkronisasi Map Phase 10–13 & Studio Publish API (Selesai)
- [x] Perbaiki crash `TypeError` pada `studio_sync.py` saat tarik dadu JSON/gambar (`base_hex`/`pip_hex`/`emission_energy`/`show_pips`)
- [x] Tambah dukungan deteksi & pemetaan otomatis **UV Atlas 3×2** (6 sisi berbeda) di `operators/dice.py`
- [x] Sinkronkan 18 `CENTER_STYLES`, 19 `YARD_DECOS`, 11 `TILE_STYLES`, dan `board.elevation` (`flat`/`rolling`/`pyramid` + `amp`) 1:1 dengan `3d-ludo` di `ludo_board.py`, `properties.py`, `map.py`, `studio_sync.py`, dan `panels/main.py`
- [x] Perbaiki bug `publish_via_studio_api()` yang menimpa `kind="dice"` menjadi `"pawn"` & dukung autentikasi `X-Admin-Key` + parameter `qa_status` (`review`/`published`/`draft`) + unlock `rank`
- [x] Naikkan versi ke `0.9.1`, jalankan `test_utils.py` + `smoke_test_addon.py`, dan build `exports/ludo3d_dlc_tools_v0.9.1.zip`

## Fase 9 — v0.9.2: Auto-Bake Material BlenderKit / Prosedural untuk Dadu 3D (Selesai)
- [x] Tambah `_find_upstream_image()` rekursif (menembus `Mix Color`, `Hue/Sat`, `ColorRamp`, dan `ShaderNodeGroup` BlenderKit) di `operators/dice.py`
- [x] Tambah `_bake_material_to_png()` (Auto-Bake Cycles CPU `512×512` PNG via plane UV penuh + cleanup otomatis) untuk material prosedural & node campuran BlenderKit, dengan fallback otomatis ke gambar upstream bila Cycles bake tidak tersedia
- [x] Rilis `exports/ludo3d_dlc_tools_v0.9.2.zip` + tag `v0.9.2`

## Catatan / Backlog
- [ ] Preset ekspor khusus map besar (batas ukuran file DLC)
- [ ] Batch export banyak pion sekaligus
- [ ] Integrasi `gen_pawns.py` / `gen_buddy_variants.py` sebagai sumber varian
- [ ] Dukungan atlas tekstur dadu/bendera (kind `dice` / `flag`)
