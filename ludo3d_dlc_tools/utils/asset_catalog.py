"""asset_catalog.py — katalog pion & papan 3D Ludo dari Web Studio & server DLC (tanpa bpy).

Mirip BlenderKit: ambil daftar 36+ pion & papan bawaan + DLC live agar bisa
di-import 1-klik ke viewport Blender untuk di-edit atau Save As ID baru.
"""
import hashlib
import json
import os
import urllib.request

DEFAULT_RAW_BASE = "https://raw.githubusercontent.com/tmminunion/3d-ludo/main"


def _fetch_json(url, timeout=20):
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Ludo3DBlenderAddon/0.4"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _resolve_asset_url(raw_url, studio_url):
    u = str(raw_url or "").strip()
    if not u:
        return ""
    if u.startswith("http://") or u.startswith("https://"):
        return u
    clean = u.lstrip("./")
    if u.startswith("../"):
        clean = u[3:]
    # Gunakan raw GitHub atau Studio repo-assets proxy
    base = str(studio_url or "").rstrip("/")
    if base:
        return "%s/api/repo-assets/%s" % (base, clean)
    return "%s/%s" % (DEFAULT_RAW_BASE, clean)


def fetch_catalog(studio_url="https://3d-ludo-studio.vercel.app", api_base="https://thecuptip.nufat.id"):
    """Kembalikan ({"pawns": [...], "boards": [...]}, errors:list[str])."""
    pawns = []
    boards = []
    seen_pawns = set()
    seen_boards = set()
    errors = []

    # 1) Ambil katalog bawaan (36 pion + 7 papan) dari Web Studio manifest
    manifest = None
    manifest_urls = []
    if studio_url:
        manifest_urls.append(studio_url.rstrip("/") + "/api/repo-assets/web-studio/data/manifest.json")
    manifest_urls.append(DEFAULT_RAW_BASE + "/web-studio/data/manifest.json")

    for murl in manifest_urls:
        try:
            manifest = _fetch_json(murl, timeout=20)
            break
        except Exception as exc:
            errors.append("manifest (%s): %s" % (murl, exc))

    if isinstance(manifest, dict):
        errors.clear()
        for p in manifest.get("pawns") or []:
            pid = str(p.get("id") or "").strip()
            if not pid or pid in seen_pawns:
                continue
            seen_pawns.add(pid)
            kb = p.get("size_kb") or p.get("glb_size_kb") or ""
            rarity = p.get("rarity") or "CORE"
            sub = "%s%s" % (rarity, (" • %s KB" % kb) if kb else "")
            pawns.append({
                "id": pid,
                "name": str(p.get("name") or pid),
                "source": "CORE",
                "url": _resolve_asset_url(p.get("glb_url") or ("assets/pawns/%s.glb" % pid), studio_url),
                "subtitle": sub,
            })

        for d in manifest.get("dlc") or []:
            if d.get("category") != "ludo_board":
                continue
            bid = str(d.get("id") or "").strip()
            if not bid or bid in seen_boards:
                continue
            seen_boards.add(bid)
            src_file = d.get("source_file") or ("modes/ludo/boards/%s.json" % bid)
            boards.append({
                "id": bid,
                "name": str(d.get("name") or bid),
                "source": "CORE",
                "url": _resolve_asset_url(src_file, studio_url),
                "subtitle": "Papan Bawaan",
            })

    # 2) Ambil katalog DLC live dari thecuptip.nufat.id
    try:
        live = _fetch_json(str(api_base or "https://thecuptip.nufat.id").rstrip("/") + "/api/dlc?game=ludo3d", timeout=20)
        for pkg in (live.get("packages") or []):
            kind = str(pkg.get("kind") or "").lower()
            pid = str(pkg.get("id") or "").strip()
            url = str(pkg.get("url") or "").strip()
            if not pid or not url:
                continue
            ver = "v%s" % (pkg.get("version") or 1)
            unlock = pkg.get("unlock_type") or "free"
            if kind == "pawn" and pid not in seen_pawns:
                seen_pawns.add(pid)
                pawns.insert(0, {
                    "id": pid,
                    "name": str(pkg.get("title") or pid),
                    "source": "DLC",
                    "url": url,
                    "subtitle": "DLC %s • %s" % (ver, unlock),
                })
            elif kind == "ludo" and pid not in seen_boards:
                seen_boards.add(pid)
                boards.insert(0, {
                    "id": pid,
                    "name": str(pkg.get("title") or pid),
                    "source": "DLC",
                    "url": url,
                    "subtitle": "DLC %s • %s" % (ver, unlock),
                })
    except Exception as exc:
        errors.append("live dlc: %s" % exc)

    return {"pawns": pawns, "boards": boards}, errors


def default_cache_dir():
    return os.path.join(os.path.expanduser("~"), ".cache", "ludo3d_blender_assets")


def download_cached(url, filename, cache_dir=None, force=False, timeout=45):
    """Unduh file aset (.glb/.json) ke folder cache lokal dan kembalikan path-nya."""
    cdir = cache_dir or default_cache_dir()
    os.makedirs(cdir, exist_ok=True)
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    safe_name = "%s_%s" % (h, os.path.basename(filename))
    dest = os.path.join(cdir, safe_name)
    if not force and os.path.isfile(dest) and os.path.getsize(dest) > 16:
        return dest

    req = urllib.request.Request(url, headers={"User-Agent": "Ludo3DBlenderAddon/0.4"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    with open(dest, "wb") as fh:
        fh.write(data)
    return dest
