import logging
import re

from backend import BackendError, ambil_unit, terkonfigurasi

log = logging.getLogger("ai-service.data")

# Data contoh untuk pengembangan lokal saat BACKEND_API_URL belum diisi
# atau ketika backend sedang tidak bisa dihubungi.
UNITS = [
    {"nomor": "1", "harga": 850000},
    {"nomor": "2", "harga": 700000},
    {"nomor": "3", "harga": 700000},
    {"nomor": "4", "harga": 700000},
    {"nomor": "5", "harga": 600000},
    {"nomor": "6", "harga": 600000},
    {"nomor": "7", "harga": 600000},
    {"nomor": "8", "harga": 600000},
    {"nomor": "9", "harga": 600000},
    {"nomor": "10", "harga": 600000},
]
FASILITAS = ["1 kamar tidur", "1 kamar mandi dalam", "1 dapur"]
LOKASI = {
    "alamat": "Jl. Ir. H. Juanda No.9, Nagasari, Kec. Karawang Barat., Karawang, Jawa Barat 41312",
    "maps_url": "https://maps.app.goo.gl/UGw48oA23BagLs439?g_st=iw",
}
KONTAK = {"nama": "Sandy (Admin)", "wa": "+62 812-8082-5190"}


def _filter_unit(units, pesan):
    teks = pesan.lower()
    hasil_cari = re.search(r"unit\s*(?:no\.?|nomor)?\s*(\d+)", teks)
    if hasil_cari:
        nomor_unit = int(hasil_cari.group(1))
        return [unit for unit in units if int(unit["nomor"]) == nomor_unit]

    # Filter status hanya berlaku untuk data backend yang memang punya status.
    if any(unit.get("status") for unit in units):
        if re.search(r"\bkosong\b", teks):
            return [unit for unit in units if str(unit.get("status", "")).lower() == "kosong"]
        if re.search(r"\bterisi\b", teks):
            return [unit for unit in units if str(unit.get("status", "")).lower() == "terisi"]
    return units


def ambil_data(intent, pesan):
    """Data untuk satu intent. Mengembalikan None jika intent itu tidak butuh data dari sini."""
    if intent == "cek_unit":
        if terkonfigurasi():
            try:
                return {"units": _filter_unit(ambil_unit(), pesan)}
            except BackendError as error:
                log.warning("Data unit backend gagal, memakai data contoh. Detail: %s", error)
        return {"units": _filter_unit(UNITS, pesan)}
    if intent == "tanya_fasilitas":
        return {"fasilitas": FASILITAS}
    if intent == "info_lokasi":
        return LOKASI
    if intent == "info_kontak":
        return KONTAK
    return None
