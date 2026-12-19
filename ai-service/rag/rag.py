import logging
import os
from pathlib import Path
from threading import Lock

log = logging.getLogger("ai-service.rag")

BASE_DIR = Path(__file__).resolve().parent
ATURAN_PATH = BASE_DIR / "aturan_kontrakan2.md"

_siap = None
_lock = Lock()


class RagError(Exception):
    pass


def _siapkan():
    """Muat dokumen, embedding, dan indeks FAISS sekali saja (lazy)."""
    global _siap
    with _lock:
        if _siap is not None:
            return _siap

        try:
            import faiss
            import numpy as np
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise RagError(
                "dependensi RAG belum terpasang; jalankan "
                "pip install -r rag/requirements_rag.txt"
            ) from error

        if not ATURAN_PATH.exists():
            raise RagError(f"dokumen aturan tidak ditemukan: {ATURAN_PATH}")

        teks_aturan = ATURAN_PATH.read_text(encoding="utf-8")
        chunks = ["## " + bagian.strip() for bagian in teks_aturan.split("## ") if bagian.strip()]
        if not chunks:
            raise RagError(f"dokumen aturan kosong: {ATURAN_PATH}")

        nama_model = os.getenv("RAG_EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        log.info("Memuat model embedding RAG: %s", nama_model)
        embed_model = SentenceTransformer(nama_model)
        embeddings = embed_model.encode(chunks, normalize_embeddings=True)

        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(np.asarray(embeddings, dtype="float32"))

        _siap = (chunks, embed_model, index, np)
        log.info("Indeks RAG siap: %d potongan aturan dari %s", len(chunks), ATURAN_PATH.name)
        return _siap


def _panggil_gemini(prompt):
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RagError("GEMINI_API_KEY / GOOGLE_API_KEY belum diisi")

    from google import genai
    from google.genai import types

    klien = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30000))
    respons = klien.models.generate_content(
        model=os.getenv("RAG_GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=1024),
    )
    teks = (respons.text or "").strip()
    if not teks:
        raise RagError("Gemini mengembalikan jawaban kosong untuk RAG")
    return teks


def jawab_aturan(pertanyaan: str, top_k: int = 3):
    """Cari aturan relevan di FAISS, lalu minta Gemini menjawab dari konteks itu.

    Mengembalikan (jawaban, indeks_terpilih, skor).
    """
    chunks, embed_model, index, np = _siapkan()

    q_emb = embed_model.encode([pertanyaan], normalize_embeddings=True)
    skor, indeks = index.search(np.asarray(q_emb, dtype="float32"), int(top_k))
    konteks_ditemukan = "\n\n".join(chunks[i] for i in indeks[0])

    prompt = f"""Kamu adalah asisten virtual WhatsApp untuk Kontrakan Hj. Yuyun.
Tugasmu: Jawablah pertanyaan penyewa HANYA berdasarkan konteks aturan kontrakan di bawah ini.

Aturan Menjawab:
- Gunakan bahasa yang ramah, singkat, dan sopan (sesuaikan bahasa penyewa: Indonesia atau Sunda).
- Jangan menjawab dengan "wa'alaikumussalam" jika penyewa tidak mengucapkan salam.
- Sertakan kode/nomor pasal aturan yang menjadi dasar jawaban (contoh: Pasal F.4).
- Jika pertanyaan di luar topik kontrakan atau tidak ada di dalam konteks aturan, tolak dengan sopan, katakan bahwa informasi tersebut tidak tersedia, dan sarankan menghubungi pemilik kontrakan. Jangan mengarang jawaban!

CONTOH FORMAT JAWABAN (FEW-SHOT):
Tanya: Boleh merokok di dalam kamar nggak kak?
Jawab: Halo Kak! Mohon maaf, tidak diperbolehkan merokok di dalam ruangan unit ya (Pasal B.1). Terima kasih atas kerja samanya! 😊

Tanya: Di kontrakan ada fasilitas kolam renang?
Jawab: Halo Kak! Mohon maaf, saya hanya dapat membantu menjawab seputar aturan Kontrakan Hj. Yuyun, dan informasi fasilitas tersebut tidak tercantum dalam aturan kami. Untuk info lebih lanjut, silakan hubungi Ibu Hj. Yuyun secara langsung ya. 🙏

KONTEKS ATURAN:
{konteks_ditemukan}

PERTANYAAN PENYEWA:
{pertanyaan}
"""
    return _panggil_gemini(prompt), indeks[0], skor[0]


if __name__ == "__main__":
    contoh_tanya = "Kak boleh bawa kucing peliharaan ke kontrakan nggak?"
    jawaban, _, _ = jawab_aturan(contoh_tanya)
    print(f"Tanya   : {contoh_tanya}")
    print(f"Jawaban : {jawaban}")
