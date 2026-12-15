import re

UNITS = [
    {"nomor": "1", "tipe": "Non-AC", "harga": 650000, "status": "terisi"},
    {"nomor": "2", "tipe": "AC", "harga": 850000, "status": "kosong"},
    {"nomor": "3", "tipe": "AC", "harga": 850000, "status": "kosong"},
    {"nomor": "4", "tipe": "Non-AC", "harga": 650000, "status": "terisi"},
]
FASILITAS = ["Kasur", "Lemari", "Kamar mandi dalam", "WiFi", "Parkir motor", "Dapur bersama"]
LOKASI = {"alamat": "Jl. Contoh No. 1, Bandung (DATA CONTOH)", "patokan": "Dekat minimarket (DATA CONTOH)",
          "maps_url": "https://maps.example.com/kontrakan"}
KONTAK = {"nama": "Admin Kontrakan (DATA CONTOH)", "wa": "+62 812-0000-0000", "jam_layanan": "08.00-20.00 WIB"}


def ambil_data(intent, pesan):
    """Data untuk satu intent. Mengembalikan None jika intent itu tidak butuh data dari sini."""
    if intent == "cek_unit":
        hasil_cari = re.search(r"unit\s*(?:no\.?|nomor)?\s*(\d+)", pesan.lower())   
        if hasil_cari:
            nomor_unit = hasil_cari.group(1)
            return {"units": [unit for unit in UNITS if unit["nomor"] == nomor_unit]}
        return {"units": [unit for unit in UNITS if unit["status"] == "kosong"]}
    if intent == "tanya_fasilitas":
        return {"fasilitas": FASILITAS}
    if intent == "info_lokasi":
        return LOKASI
    if intent == "info_kontak":
        return KONTAK
    return None