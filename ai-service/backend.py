import json
import logging
import os
import urllib.error
import urllib.request
from threading import Lock

log = logging.getLogger("ai-service.backend")

BASE_URL = os.getenv("BACKEND_API_URL", "").rstrip("/")
TIMEOUT = float(os.getenv("BACKEND_TIMEOUT", "5"))
_token = os.getenv("BACKEND_API_TOKEN") or None
_lock = Lock()


class BackendError(Exception):
    pass


def terkonfigurasi():
    return bool(BASE_URL)


def _kirim(method, path, body=None, token=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    permintaan = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(permintaan, timeout=TIMEOUT) as respons:
            return json.loads(respons.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise BackendError(f"gagal menghubungi backend {path}: {error}") from error


def _login():
    email = os.getenv("BACKEND_EMAIL")
    kata_sandi = os.getenv("BACKEND_KATA_SANDI")
    if not (email and kata_sandi):
        raise BackendError("BACKEND_EMAIL / BACKEND_KATA_SANDI belum diisi")
    try:
        isi = _kirim("POST", "/api/v1/auth/login", {"email": email, "kata_sandi": kata_sandi})
    except urllib.error.HTTPError as error:
        raise BackendError(f"login backend ditolak (HTTP {error.code})") from error
    token = (isi.get("data") or {}).get("token")
    if not token:
        raise BackendError("respons login backend tidak berisi data.token")
    log.info("Login backend berhasil")
    return token


def _pastikan_token(ulang=False):
    global _token
    with _lock:
        if ulang or not _token:
            _token = _login()
        return _token


def ambil_unit():
    if not BASE_URL:
        raise BackendError("BACKEND_API_URL belum diisi")

    try:
        isi = _kirim("GET", "/api/v1/unit", token=_pastikan_token())
    except urllib.error.HTTPError as error:
        if error.code != 401:
            raise BackendError(f"GET /api/v1/unit gagal (HTTP {error.code})") from error
        isi = _kirim("GET", "/api/v1/unit", token=_pastikan_token(ulang=True))

    data = isi.get("data", isi) if isinstance(isi, dict) else isi
    if isinstance(data, dict):
        for kunci in ("unit", "units", "items"):
            if isinstance(data.get(kunci), list):
                data = data[kunci]
                break
    if not isinstance(data, list):
        raise BackendError("bentuk data unit dari backend tidak dikenal")

    hasil = []
    for unit in data:
        if not isinstance(unit, dict):
            continue
        kode = str(unit.get("kode_unit") or "")
        angka = "".join(c for c in kode if c.isdigit())
        try:
            harga = int(unit.get("harga_per_bulan"))
        except (TypeError, ValueError):
            continue
        if not angka:
            continue
        hasil.append({
            "nomor": str(int(angka)),
            "tipe": str(unit.get("tipe") or ""),
            "harga": harga,
            "status": str(unit.get("status") or ""),
        })
    return hasil
