# TODO — Blender Addons 3D Ludo

Legenda: `[x]` selesai · `[ ]` belum

## Fase 0 — Setup (Selesai)
- [x] Buat folder `~/blender-addons` + subfolder (`ludo3d_dlc_tools`, `scripts`, `docs`, `samples`, `exports`)
- [x] `git init` + `.gitignore`
- [x] Tulis `PLAN.md` dan `TODO.md`
- [ ] Tulis `README.md` (cara install addon + cara test headless)
- [ ] Salin 2–3 sampel GLB dari `~/3d-ludo/assets/pawns` ke `samples/` untuk test
- [ ] Salin 1 contoh map JSON dari `~/3d-ludo/maps` ke `samples/`

## Fase 1 — Tool Headless (Termux, tanpa Blender)
- [ ] `scripts/validate_glb.py` — cek tris, ukuran file, tinggi, pivot, nama material (`TeamPrimary/Accent/Glow`) pakai `trimesh`/`pygltflib`
- [ ] `scripts/validate_map_json.py` — port aturan `MapLoader.validate` (12 kunci palet, tipe data)
- [ ] `scripts/make_manifest.py` — hitung `sha256`, sanitasi ID (`[a-z0-9_]`), tulis entry manifest (`id, kind, version, url, thumb_url, sha256`)
- [ ] `scripts/build_zip.sh` — zip `ludo3d_dlc_tools/` jadi `exports/ludo3d_dlc_tools_vX.Y.Z.zip`
- [ ] `utils/` murni Python (tanpa `bpy`): `naming.py`, `hashing.py`, `manifest.py`, `glb_checks.py`
- [ ] Test semua `utils/` di Termux dengan sampel

## Fase 2 — Skeleton Addon
- [ ] `__init__.py` dengan `bl_info` (Blender 4.2+), `register()` / `unregister()`
- [ ] `blender_manifest.toml` untuk Extensions format
- [ ] `preferences.py`: path project `3d-ludo`, API base (default `https://thecuptip.nufat.id`), admin key (field password)
- [ ] N-panel "Ludo3D" di 3D Viewport dengan 4 sub-panel (Pawn, Map, DLC, Project)
- [ ] Cek syntax: `python3 -m py_compile` semua file

## Fase 3 — Modul A: Pawn/Karakter
- [ ] Operator **Normalize Pawn** (pivot kaki, tinggi 1.8, hadap +Z, apply transform)
- [ ] Operator **Setup Team Materials** (slot `TeamPrimary/TeamAccent/TeamGlow`)
- [ ] Operator **Budget Check** (tris, material, estimasi ukuran) + tampil hasil di panel
- [ ] Operator **Decimate to Budget** (target < 4000 tris)
- [ ] Operator **Export Pawn GLB** (preset export sesuai Godot)
- [ ] Uji hasil export dengan `validate_glb.py`
- [ ] Uji import GLB hasil export ke game (sync ke HP / load di Godot)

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
