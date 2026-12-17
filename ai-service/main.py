try:                                      
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import logging
from itertools import count
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field, field_validator

import data
import generator as gen
from classifier import IntentClassifier, KeluhanClassifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("ai-service")

intent_classifier = IntentClassifier()
keluhan_classifier = KeluhanClassifier()
penyusun_jawaban = gen.Generator()
nomor_keluhan = count(1)                 

app = FastAPI(title="Asisten Kontrakan Cerdas - AI Service", version="1.0.0",
              description="Intent classifier buatan sendiri + jawaban Gemini (cadangan: template).")


class ChatRequest(BaseModel):
    pesan: str = Field(..., min_length=1, max_length=500, examples=["unit 2 kosong nggak?"])
    penyewa_id: int | None = Field(
        None, examples=[12],
        description="Tidak dipakai saat ini (data tagihan tidak dilayani lewat chat). Dipertahankan agar kontrak "
                    "dengan backend tidak berubah.")

    @field_validator("pesan")
    @classmethod
    def tidak_kosong(cls, nilai):
        nilai = nilai.strip()
        if not nilai:
            raise ValueError("pesan tidak boleh kosong")
        return nilai


class ChatResponse(BaseModel):
    intent: str
    confidence: float
    jawaban: str
    sumber: Literal["gemini", "template"]
    kategori_keluhan: str | None = None
    kategori_confidence: float | None = None


class ComplaintRequest(BaseModel):
    pesan: str = Field(..., min_length=1, max_length=500, examples=["keran air di kamar mandi mati"])

    @field_validator("pesan")
    @classmethod
    def tidak_kosong(cls, nilai):
        nilai = nilai.strip()
        if not nilai:
            raise ValueError("pesan tidak boleh kosong")
        return nilai


class ComplaintResponse(BaseModel):
    kategori: str
    confidence: float


@app.get("/health")
def health():
    return {"status": "ok"}


def buat_jawaban(intent, pesan):
    """Mengembalikan (jawaban, sumber)."""
    kontak = gen.teks_kontak(data.ambil_data("info_kontak", pesan))    

    if intent == "lainnya":
        return gen.jawaban_lainnya(kontak), "template"
    if intent in ("cek_jatuh_tempo", "status_pembayaran"):            
        return gen.jawaban_tagihan(kontak), "template"
    if intent == "tanya_aturan":                                     
        return gen.jawaban_aturan_belum(kontak), "template"
    if intent == "keluhan":
        return gen.jawaban_keluhan(next(nomor_keluhan)), "template"

    data_intent = data.ambil_data(intent, pesan)
    if intent in gen.INTENT_GEMINI:
        return penyusun_jawaban.rangkai(intent, pesan, data_intent)
    return gen.template(intent, data_intent), "template"                

@app.post("/chat", response_model=ChatResponse)
def chat(permintaan: ChatRequest):
    intent, confidence = intent_classifier.predict(permintaan.pesan)
    kategori, keyakinan_kategori = (None, None)
    if intent == "keluhan":
        kategori, keyakinan_kategori = keluhan_classifier.predict(permintaan.pesan)
    jawaban, sumber = buat_jawaban(intent, permintaan.pesan)
    log.info("chat intent=%s confidence=%.2f sumber=%s kategori=%s", intent, confidence, sumber, kategori)
    return ChatResponse(intent=intent, confidence=confidence, jawaban=jawaban, sumber=sumber,
                        kategori_keluhan=kategori, kategori_confidence=keyakinan_kategori)


@app.post("/complaint-category", response_model=ComplaintResponse)
def complaint_category(permintaan: ComplaintRequest):
    kategori, confidence = keluhan_classifier.predict(permintaan.pesan)
    log.info("complaint-category kategori=%s confidence=%.2f", kategori, confidence)
    return ComplaintResponse(kategori=kategori, confidence=confidence)