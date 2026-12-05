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

## Catatan / Backlog
- [ ] Preset ekspor khusus map besar (batas ukuran file DLC)
- [ ] Batch export banyak pion sekaligus
- [ ] Integrasi `gen_pawns.py` / `gen_buddy_variants.py` sebagai sumber varian
- [ ] Dukungan atlas tekstur dadu/bendera (kind `dice` / `flag`)
