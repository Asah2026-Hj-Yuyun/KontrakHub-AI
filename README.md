# Kontrakan Cerdas

Pengembangan fitur Artificial Intelligence untuk sistem Kontrakan Cerdas.

## AI Features

- Intent Classification
- Generative AI (Gemini API)
- Retrieval-Augmented Generation (RAG)
- Complaint Classification

## Project Structure

- `ml-training/` : Dataset, preprocessing, dan training model.
- `ai-service/` : Backend AI menggunakan FastAPI.
- `dokumen-api/` : Dokumen backend Fullstack; kontrak API AI ada di `dokumen-api/KONTRAK-API-AI.md`.

## API AI Service

Jalankan dari folder `ai-service/`:

```bash
pip install -r requirements.txt
pip install -r rag/requirements_rag.txt   # untuk tanya_aturan (RAG)
uvicorn main:app --reload --port 8000
```

Swagger di `/docs`.

- `GET /health`
- `POST /chat` — `{ "pesan": "...", "penyewa_id": 12 }`; untuk intent `keluhan` respons menyertakan `kategori_keluhan` dan `kategori_confidence`.
  Semua intent memakai Gemini untuk merangkum jawaban (termasuk membalas dalam Bahasa Sunda); `tanya_aturan` dijawab lewat RAG (FAISS + embedding multilingual + Gemini). Jika Gemini/dependensi RAG gagal, jawaban otomatis memakai template (`sumber: "template"`).
- `POST /complaint-category` — `{ "pesan": "..." }` -> `{ "kategori": "air", "confidence": 0.91 }` (kategori: `air`, `kebocoran`, `listrik`, `respon_perbaikan`, fallback `tidak_jelas`).

Daftar endpoint backend yang dibutuhkan dan kontrak lengkap ada di `dokumen-api/KONTRAK-API-AI.md`. Agar `cek_unit` memakai data asli, isi `BACKEND_API_URL` (plus `BACKEND_API_TOKEN` atau `BACKEND_EMAIL`/`BACKEND_KATA_SANDI`) di `.env`; tanpa itu dipakai data dummy `data.py`.

## Main Quest

Pengembangan model Intent Classifier untuk mengidentifikasi maksud pertanyaan penyewa melalui WhatsApp menggunakan Bahasa Indonesia, Sunda, dan campuran.