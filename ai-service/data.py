import logging
import re

from backend import BackendError, ambil_unit, terkonfigurasi

log = logging.getLogger("ai-service.data")

# Data contoh untuk pengembangan lokal saat BACKEND_API_URL belum diisi
# atau ketika backend sedang tidak bisa dihubungi.
UNITS = [
    {"nomor": "1", "tipe": "Non-AC", "harga": 650000, "status": "terisi"},
    {"nomor": "2", "tipe": "AC", "harga": 850000, "status": "kosong"},
    {"nomor": "3", "tipe": "AC", "harga": 850000, "status": "kosong"},
    {"nomor": "4", "tipe": "Non-AC", "harga": 650000, "status": "terisi"},
]
FASILITAS = ["1 kamar tidur", "1 kamar mandi dalam", "1 dapur"]
LOKASI = {"alamat": "Jl. Ir. H. Juanda No.9, Nagasari, Kec. Karawang Bar., Karawang, Jawa Barat 41312", "patokan": "Dekat minimarket (DATA CONTOH)",
          "maps_url": "https://maps.app.goo.gl/UGw48oA23BagLs439?g_st=iw"}
KONTAK = {"nama": "Sandy (Admin)", "wa": "+62 812-8082-5190", "jam_layanan": "08.00-20.00 WIB"}


def _filter_unit(units, pesan):
    hasil_cari = re.search(r"unit\s*(?:no\.?|nomor)?\s*(\d+)", pesan.lower())
    if hasil_cari:
        nomor_unit = int(hasil_cari.group(1))
        return [unit for unit in units if int(unit["nomor"]) == nomor_unit]
    return [unit for unit in units if unit["status"] == "kosong"]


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
