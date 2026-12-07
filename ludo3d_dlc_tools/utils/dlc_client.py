"""dlc_client.py — klien HTTP stdlib untuk katalog live DLC, zip paket, dan 1-klik publish (tanpa bpy)."""
import base64
import http.cookiejar
import json
import os
import urllib.error
import urllib.request
import uuid
import zipfile


def fetch_live_catalog(api_base, game="ludo3d", timeout=20):
    """Ambil daftar paket DLC aktif dari server. Kembalikan (packages:list, error:str)."""
    base = str(api_base or "https://thecuptip.nufat.id").rstrip("/")
    url = "%s/api/dlc?game=%s" % (base, game)
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Ludo3DBlenderAddon/0.5"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pkgs = data.get("packages", []) if isinstance(data, dict) else []
            return pkgs, ""
    except Exception as exc:
        return [], "Gagal ambil katalog DLC: %s" % exc


def next_version_for_id(packages, pkg_id):
    """Hitung versi berikutnya dari katalog live. Kembalikan (next_ver:int, existing:dict|None)."""
    for p in packages or []:
        if str(p.get("id", "")).strip() == str(pkg_id or "").strip():
            try:
                cur = int(p.get("version") or 1)
            except (TypeError, ValueError):
                cur = 1
            return max(cur + 1, 1), p
    return 1, None


def encode_multipart(fields, file_field, filename, file_bytes, content_type="application/octet-stream", extra_files=None):
    """Bangun body multipart/form-data murni stdlib (mendukung file utama + thumbnail opsional)."""
    boundary = "----Ludo3DAddon" + uuid.uuid4().hex
    chunks = []
    for k, v in fields.items():
        chunks.append(("--" + boundary + "\r\n").encode("utf-8"))
        chunks.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode("utf-8"))
        chunks.append((str(v) + "\r\n").encode("utf-8"))

    all_files = [(file_field, filename, file_bytes, content_type)]
    if extra_files:
        all_files.extend(extra_files)
    for f_field, f_name, f_bytes, f_ct in all_files:
        chunks.append(("--" + boundary + "\r\n").encode("utf-8"))
        chunks.append(
            ('Content-Disposition: form-data; name="%s"; filename="%s"\r\n' % (f_field, f_name)).encode("utf-8")
        )
        chunks.append(("Content-Type: %s\r\n\r\n" % f_ct).encode("utf-8"))
        chunks.append(f_bytes)
        chunks.append(b"\r\n")

    chunks.append(("--" + boundary + "--\r\n").encode("utf-8"))
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def publish_direct_to_dlc_server(api_base, admin_key, payload, timeout=30):
    """Upsert metadata DLC langsung ke /api/dlc dengan X-Admin-Key."""
    if not admin_key:
        raise ValueError("Admin Key belum diisi (set env LUDO3D_ADMIN_KEY atau isi di Preferences).")
    url = str(api_base or "https://thecuptip.nufat.id").rstrip("/") + "/api/dlc"
    body = dict(payload)
    body["action"] = "upsert"
    body.setdefault("target_games", "ludo3d")
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=raw,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "X-Admin-Key": admin_key,
            "User-Agent": "Ludo3DBlenderAddon/0.5",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")
            try:
                return json.loads(text)
            except Exception:
                return {"raw": text}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("Server DLC menolak (%d): %s" % (exc.code, err_body[:240])) from exc


def _guess_content_type(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    return {
        ".glb": "model/gltf-binary",
        ".json": "application/json",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(ext, "application/octet-stream")


def publish_via_studio_api(studio_url, pin, kind, meta, file_path, timeout=90, thumb_path=None, admin_key=""):
    """1-Klik Publish via 3D Ludo Studio Next.js (PIN cookie atau X-Admin-Key -> /api/publish-dlc + auto thumbnail)."""
    base = str(studio_url or "https://3d-ludo-studio.vercel.app").rstrip("/")
    pin_str = str(pin or "").strip()
    akey_str = str(admin_key or "").strip()
    if not pin_str and not akey_str:
        raise ValueError("PIN Web Studio atau Admin Key belum diisi (isi di Edit > Preferences > Add-ons > Ludo3D DLC Tools).")
    if not os.path.isfile(file_path):
        raise FileNotFoundError("File aset tidak ditemukan: %s" % file_path)

    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    # 1) Login dengan PIN -> dapatkan HttpOnly session cookie (hanya jika PIN diisi)
    cookie_pairs = []
    if pin_str:
        login_req = urllib.request.Request(
            base + "/api/auth/login",
            data=json.dumps({"pin": pin_str}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "Ludo3DBlenderAddon/0.9"},
        )
        try:
            with opener.open(login_req, timeout=20) as resp:
                raw_set_cookies = resp.headers.get_all("Set-Cookie") or []
                for sc in raw_set_cookies:
                    pair = sc.split(";", 1)[0].strip()
                    if "=" in pair:
                        cookie_pairs.append(pair)
                login_data = json.loads(resp.read().decode("utf-8"))
                if not login_data.get("ok"):
                    raise RuntimeError(login_data.get("error") or "Login PIN Studio gagal")
        except urllib.error.HTTPError as exc:
            if not akey_str:
                err_body = exc.read().decode("utf-8", errors="replace")
                raise RuntimeError("Login PIN Studio ditolak (%d): %s" % (exc.code, err_body[:200])) from exc

    thumb_bytes = None
    if thumb_path and os.path.isfile(thumb_path):
        with open(thumb_path, "rb") as tfh:
            thumb_bytes = tfh.read()

    # 2) Upload ke /api/publish-dlc (+ thumbnail jika ada)
    kind_clean = str(kind).strip().lower() or "pawn"
    if kind_clean == "ludo":
        with open(file_path, "r", encoding="utf-8") as fh:
            board_obj = json.load(fh)
        payload = dict(meta)
        payload["kind"] = "ludo"
        payload["data"] = board_obj
        if thumb_bytes and len(thumb_bytes) > 64:
            payload["thumb_base64"] = base64.b64encode(thumb_bytes).decode("ascii")
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ctype = "application/json; charset=utf-8"
    else:
        with open(file_path, "rb") as fh:
            asset_bytes = fh.read()
        fields = {k: str(v) for k, v in meta.items() if v is not None}
        fields["kind"] = kind_clean
        extra = []
        if thumb_bytes and len(thumb_bytes) > 64:
            extra.append(("thumb", os.path.basename(thumb_path), thumb_bytes, _guess_content_type(thumb_path)))
        body_bytes, ctype = encode_multipart(
            fields,
            file_field="file",
            filename=os.path.basename(file_path),
            file_bytes=asset_bytes,
            content_type=_guess_content_type(file_path),
            extra_files=extra,
        )

    pub_headers = {
        "Content-Type": ctype,
        "Accept": "application/json",
        "User-Agent": "Ludo3DBlenderAddon/0.9",
    }
    if cookie_pairs:
        pub_headers["Cookie"] = "; ".join(cookie_pairs)
    if akey_str:
        pub_headers["X-Admin-Key"] = akey_str

    pub_req = urllib.request.Request(
        base + "/api/publish-dlc",
        data=body_bytes,
        method="POST",
        headers=pub_headers,
    )
    try:
        with opener.open(pub_req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("Publish via Studio gagal (%d): %s" % (exc.code, err_body[:240])) from exc


def create_dlc_zip(file_path, entry, out_zip_path, thumb_path=None):
    """Buat arsip ZIP paket DLC berisi aset + manifest.json (+ thumbnail opsional)."""
    os.makedirs(os.path.dirname(os.path.abspath(out_zip_path)), exist_ok=True)
    with zipfile.ZipFile(out_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(file_path, arcname=os.path.basename(file_path))
        zf.writestr("manifest.json", json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
        if thumb_path and os.path.isfile(thumb_path):
            zf.write(thumb_path, arcname="thumb" + os.path.splitext(thumb_path)[1].lower())
    return out_zip_path


def fetch_studio_catalog(studio_url, kind="all", timeout=20):
    """Ambil katalog aset & prefab baca-saja dari 3D Ludo Studio (/api/assets/catalog)."""
    base = str(studio_url or "https://3d-ludo-studio.vercel.app").rstrip("/")
    url = "%s/api/assets/catalog?kind=%s&include_prefabs=1" % (base, kind)
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Ludo3DBlenderAddon/0.6"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not isinstance(data, dict) or not data.get("ok"):
                return [], [], str(data.get("error") if isinstance(data, dict) else "Respon katalog tidak valid")
            return data.get("assets", []), data.get("prefabs", []), ""
    except Exception as exc:
        return [], [], "Gagal tarik katalog Studio: %s" % exc


def download_asset_file(url, dest_path, timeout=45):
    """Unduh file aset (GLB/JSON) dari URL publik ke path lokal."""
    os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Ludo3DBlenderAddon/0.6"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    with open(dest_path, "wb") as fh:
        fh.write(raw)
    return dest_path


def validate_via_studio_api(studio_url, pin, file_path, pkg_id="", kind="", timeout=45):
    """Validasi berkas aset lewat validator bersama Studio (/api/validate-asset)."""
    base = str(studio_url or "https://3d-ludo-studio.vercel.app").rstrip("/")
    if not pin:
        raise ValueError("PIN Web Studio belum diisi di Preferences add-on.")
    if not os.path.isfile(file_path):
        raise FileNotFoundError("File aset tidak ditemukan: %s" % file_path)

    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    login_req = urllib.request.Request(
        base + "/api/auth/login",
        data=json.dumps({"pin": str(pin).strip()}).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "Ludo3DBlenderAddon/0.6"},
    )
    cookie_pairs = []
    try:
        with opener.open(login_req, timeout=20) as resp:
            for sc in resp.headers.get_all("Set-Cookie") or []:
                pair = sc.split(";", 1)[0].strip()
                if "=" in pair:
                    cookie_pairs.append(pair)
            login_data = json.loads(resp.read().decode("utf-8"))
            if not login_data.get("ok"):
                raise RuntimeError(login_data.get("error") or "Login PIN Studio gagal")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("Login PIN Studio ditolak (%d): %s" % (exc.code, err_body[:200])) from exc

    with open(file_path, "rb") as fh:
        file_bytes = fh.read()

    fields = {}
    if pkg_id:
        fields["id"] = str(pkg_id).strip()
    if kind:
        fields["kind"] = str(kind).strip()

    ext = os.path.splitext(file_path)[1].lower()
    ctype_file = "model/gltf-binary" if ext == ".glb" else "application/json" if ext == ".json" else "application/octet-stream"
    body_bytes, ctype = encode_multipart(
        fields,
        file_field="file",
        filename=os.path.basename(file_path),
        file_bytes=file_bytes,
        content_type=ctype_file,
    )
    headers = {
        "Content-Type": ctype,
        "Accept": "application/json",
        "User-Agent": "Ludo3DBlenderAddon/0.6",
    }
    if cookie_pairs:
        headers["Cookie"] = "; ".join(cookie_pairs)

    val_req = urllib.request.Request(base + "/api/validate-asset", data=body_bytes, method="POST", headers=headers)
    try:
        with opener.open(val_req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                raise RuntimeError(data.get("error") or "Validasi Studio gagal")
            return data.get("validation") or {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("Validator Studio menolak (%d): %s" % (exc.code, err_body[:240])) from exc
