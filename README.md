# blender-addons — Ludo3D DLC Tools

Addon Blender untuk menyiapkan pion/karakter (GLB), map, dan paket DLC game **3D Ludo** (`~/3d-ludo`).
Rencana: `PLAN.md` · Tugas: `TODO.md`.

## Pasang di Blender (4.2+)
```
python3 scripts/build_zip.py            # exports/ludo3d_dlc_tools_v0.1.0.zip (Extension)
python3 scripts/build_zip.py --legacy   # versi add-on lama (Blender < 4.2)
```
Blender: Edit > Preferences > Add-ons > panah kanan atas > Install from Disk > pilih zip.
Panel: 3D Viewport > tekan `N` > tab **Ludo3D**. Atur path project di preferences addon.

## Katalog visual (v0.7.0)
Panel **Ludo3D > Katalog Pion & Map** > **Buka Katalog Visual**: popup grid thumbnail 5 kolom (tab Pion / Map, kolom cari, paginasi).
Klik kartu untuk import pion atau memuat template papan 1:1. Thumbnail diunduh di thread latar ke `~/.cache/ludo3d_blender_assets`;
kartu tanpa gambar menampilkan placeholder. List teks lama di panel tetap ada sebagai cadangan.

## Tes di Termux (tanpa Blender)
```
python3 scripts/validate_glb.py ~/3d-ludo/assets/pawns --quiet
python3 scripts/validate_map_json.py samples/island.json
python3 scripts/make_manifest.py samples/ninja_hijau.glb --kind pawn --id ninja_hijau --url https://...
python3 scripts/test_utils.py           # uji logika murni (matematika normalisasi, check_info, manifest)
python3 scripts/smoke_test_addon.py     # register/unregister dengan bpy palsu
```
Logika di `ludo3d_dlc_tools/utils/` tidak memakai `bpy`, jadi bisa dites di sini.

## Keamanan
Admin key upload DLC: pakai env `LUDO3D_ADMIN_KEY`; jangan ditulis ke repo. Kolom di preferences tersimpan polos di userpref Blender.

## Alur pion di Blender
1. Pilih mesh pion > panel **Pion / Karakter** > **Normalisasi Pion** (pion harus menghadap -Y di Blender agar menghadap +Z di Godot).
2. Pilih slot material, klik **Primary / Accent / Glow** (minimal satu agar warna tim tampil).
3. **Cek Anggaran Pion**; bila tris > target, **Decimate ke Target**.
4. Isi **ID Pion** (a-z, 0-9, _) > **Export Pion GLB**. Hasil di folder export > `pawns/`.
