import logging
import os
import re

import prompts

log = logging.getLogger("ai-service.generator")

INTENT_GEMINI = (
    "cek_unit",
    "tanya_fasilitas",
    "info_lokasi",
    "info_kontak",
    "lainnya",
    "cek_jatuh_tempo",
    "status_pembayaran",
    "keluhan",
)

def rupiah(nominal):
    return "Rp" + f"{int(nominal):,}".replace(",", ".")

def data_ke_teks(intent, data):
    if intent == "cek_unit":
        baris_unit = []
        for unit in data["units"][:5]:
            status = f" | {unit['status']}" if unit.get("status") else ""
            baris_unit.append(f"Unit {unit['nomor']}{status} | {rupiah(unit['harga'])}/bulan")
        return "\n".join(baris_unit) or "(tidak ada unit yang cocok)"
    if intent == "tanya_fasilitas":
        return "Fasilitas: " + ", ".join(data["fasilitas"])
    if intent == "info_lokasi":
        return (f"Alamat: {data['alamat']}\nPeta: {data['maps_url']}")
    if intent == "info_kontak":
        return (f"Kontak admin: {data['nama']} ({data['wa']})")
    if intent in ("lainnya", "cek_jatuh_tempo", "status_pembayaran"):
        return f"Kontak admin: {data['kontak']}"
    if intent == "keluhan":
        return (f"Nomor keluhan: {data['nomor']}\nKontak admin: {data['kontak']}\n"
                f"Pesan penyewa: {data.get('pesan', '')}")
    raise ValueError(f"tidak ada data untuk intent {intent}")

def template(intent, data):
    if intent == "cek_unit":
        if not data["units"]:
            return "Maaf, saya belum menemukan unit yang sesuai. Silakan hubungi admin untuk info ketersediaan."
        tampil = data["units"][:5]
        baris_unit = []
        for unit in tampil:
            status = f", {unit['status']}" if unit.get("status") else ""
            baris_unit.append(f"- Unit {unit['nomor']}{status}: {rupiah(unit['harga'])}/bulan")
        catatan = ("" if all(unit.get("status") for unit in tampil)
                   else "\nKetersediaan unit silakan konfirmasi ke admin.")
        return "Info unit dan harga sewa:\n" + "\n".join(baris_unit) + catatan
    if intent == "tanya_fasilitas":
        return "Fasilitas yang tersedia: " + ", ".join(data["fasilitas"]) + "."
    if intent == "info_lokasi":
        return f"Alamat kontrakan: {data['alamat']}. Peta: {data['maps_url']}"
    if intent == "info_kontak":
        return f"Kontak admin: {data['nama']} ({data['wa']})."
    if intent == "lainnya":
        return jawaban_lainnya(data["kontak"])
    if intent in ("cek_jatuh_tempo", "status_pembayaran"):
        return jawaban_tagihan(data["kontak"])
    if intent == "keluhan":
        return jawaban_keluhan(data["nomor"])
    raise ValueError(f"tidak ada template untuk intent {intent}")


def teks_kontak(kontak):
    return f"{kontak['nama']} ({kontak['wa']})"


def jawaban_keluhan(nomor):
    return (f"Terima kasih, keluhan Anda sudah kami catat (no. #{nomor}) dan diteruskan ke admin. "
            "Jika belum, mohon sebutkan nomor kamar Anda agar mudah ditindaklanjuti.")


def jawaban_lainnya(kontak):
    return ("Maaf, saya hanya bisa membantu seputar info unit, fasilitas, lokasi, kontak, aturan, dan keluhan "
            f"kontrakan. Untuk hal lain silakan hubungi {kontak}.")


def jawaban_tagihan(kontak):
    return f"Maaf, info tagihan dan pembayaran belum bisa dilihat lewat chat ini. Silakan hubungi {kontak}."


def jawaban_aturan_belum(kontak):
    return f"Maaf, informasi aturan belum bisa saya tampilkan saat ini. Silakan tanyakan langsung ke {kontak}."

def angka_dalam(teks):
    """Semua angka dalam teks, tanpa titik/koma ribuan: 'Rp850.000' -> 850000, 'Unit 2' -> 2."""
    kumpulan_angka = set()
    for potongan in re.findall(r"\d[\d.,]*", teks):
        potongan = re.sub(r"[.,]00$", "", potongan.rstrip(".,"))          
        kumpulan_angka.add(int(re.sub(r"[.,]", "", potongan)))
    return kumpulan_angka


def jawaban_aman(jawaban, data_teks):
    """True kalau jawaban Gemini boleh dipakai. Format penulisan dibiarkan bebas (Rp 850.000, 850 ribu),
    tetapi ANGKA yang tidak ada di data dianggap karangan."""
    if not jawaban or len(jawaban) > 1000:
        return False
    angka_boleh = angka_dalam(data_teks)
    angka_boleh |= {angka // 1000 for angka in angka_boleh if angka % 1000 == 0}     
    return angka_dalam(jawaban) <= angka_boleh


class Generator:
    def __init__(self, panggil_gemini=None):
        """panggil_gemini(system_prompt, prompt) -> teks. Biarkan kosong untuk memakai Gemini asli (kalau API key ada)."""
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
        self.panggil_gemini = panggil_gemini or self._buat_panggil_gemini()

    def _buat_panggil_gemini(self):
        kunci_api = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not kunci_api:
            log.warning("GEMINI_API_KEY belum diisi: semua jawaban memakai template.")
            return None
        from google import genai
        from google.genai import types
        klien = genai.Client(api_key=kunci_api, http_options=types.HttpOptions(timeout=30000))   

        def panggil(system_prompt, prompt):
            pengaturan_dasar = dict(system_instruction=system_prompt, temperature=0.3, max_output_tokens=4096)
            try:
                konfigurasi = types.GenerateContentConfig(
                    **pengaturan_dasar, thinking_config=types.ThinkingConfig(thinking_level="low"))
                respons = klien.models.generate_content(model=self.model, contents=prompt, config=konfigurasi)
            except Exception as kesalahan:
                if getattr(kesalahan, "code", None) != 400:       
                    raise
                respons = klien.models.generate_content(
                    model=self.model, contents=prompt, config=types.GenerateContentConfig(**pengaturan_dasar))
            if not respons.text:
                log.warning("Gemini mengembalikan teks kosong.")
            return respons.text or ""
        return panggil

    def rangkai(self, intent, pesan, data):
        """Mengembalikan (jawaban, sumber). sumber = 'gemini' atau 'template'."""
        jawaban_cadangan = template(intent, data)
        if self.panggil_gemini is None:
            return jawaban_cadangan, "template"

        data_teks = data_ke_teks(intent, data)
        try:
            prompt = prompts.bangun_prompt(intent, pesan, data_teks)
            jawaban = (self.panggil_gemini(prompts.SYSTEM_PROMPT, prompt) or "").strip()
        except Exception as kesalahan:           
            log.warning(
                "Gemini gagal, memakai template. Detail: %s",
                kesalahan
                )
            return jawaban_cadangan, "template"

        if not jawaban_aman(jawaban, data_teks):
            log.warning("Jawaban Gemini ditolak (ada angka yang tidak ada di data), memakai template.")
            return jawaban_cadangan, "template"
        return jawaban, "gemini"