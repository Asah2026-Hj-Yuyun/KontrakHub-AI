# KontrakHub AI Service — Dokumentasi Teknis & Tech Stack

model : https://drive.google.com/drive/folders/1VgpwDT78VUAGyn74mPs5RKnLo5Gn9UKq?usp=sharing

## 1. Permasalahan yang Diselesaikan

Masalah yang paling dirasakan adalah kesulitan pemilik (**Ari Sandy**) memastikan kondisi unit tanpa
datang langsung ke lokasi, karena pemilik tinggal di **Bandung** sedangkan kontrakan berada di
**Karawang** dan pemilik memiliki kesibukan lain sebagai freelancer dan pengajar. Kendala di lapangan
seperti penyewa yang belum mengosongkan unit meskipun kontrak berakhir, atau sulit dihubungi hingga
memblokir kontak, mengharuskan pemilik melacak informasi melalui tetangga atau pedagang di sekitar pasar.

Pengguna utama sistem ini adalah **pemilik kontrakan** untuk memantau operasional dari jarak jauh,
sedangkan **nenek dan pengelola lokal di Karawang** berperan sebagai penyedia sumber informasi
operasional harian di lapangan. Selain itu, pertanyaan berulang dari penyewa dan calon penyewa melalui
WhatsApp (ketersediaan unit, fasilitas, lokasi, aturan, jatuh tempo, status pembayaran) membebani
pemilik karena harus dijawab satu per satu, terlebih penyewa bertanya dalam **Bahasa Indonesia, Bahasa
Sunda, atau campurannya**.

Solusi yang dikembangkan adalah prototype sistem monitoring dan pengelolaan kontrakan berbasis web
(KontrakHub) yang dilengkapi asisten chatbot WhatsApp. Kontribusi AI dalam sistem ini:

- **Model klasifikasi intent** (dilatih sendiri, 9 intent) untuk mengenali maksud pesan penyewa dan
  mengarahkannya ke alur jawaban yang tepat, seperti ketersediaan unit, fasilitas, lokasi, pembayaran,
  keluhan, atau pertanyaan aturan.
- **Fitur generatif Gemini** untuk merangkai jawaban natural dari data yang tersedia, termasuk membalas
  dalam Bahasa Sunda, dengan fallback template.
- **Sistem RAG** untuk menjawab pertanyaan aturan kontrakan berdasarkan dokumen aturan, bukan karangan.
- **Model klasifikasi jenis keluhan** (dilatih sendiri, 4 kategori + fallback) untuk mengelompokkan
  keluhan penyewa agar mudah ditindaklanjuti dan direkap admin.
- **Penolakan sopan untuk pertanyaan di luar konteks** dan pengarahan ke kontak admin.

Manfaat yang diharapkan adalah pemilik dapat memantau ketersediaan unit, data penyewa, dan status pembayaran
dari jarak jauh tanpa mengecek langsung ke lokasi, pertanyaan berulang penyewa terjawab otomatis,
keluhan tersusun per kategori, dan komunikasi tindak lanjut tetap dapat dilakukan melalui WhatsApp.

## 2. Sumber Data, Model, dan Library

### 2.1 Sumber data

| Data | Lokasi | Isi / asal-usul |
| --- | --- | --- |
| Dataset intent | `ml-training/data/intent_dataset.csv` | 30.000 baris; kolom `text`, `intent`, `language`; 9 intent; seimbang antar kelas dan bahasa. Disediakan tim Data Science; variasi kalimat dibantu Gemini dan dikoreksi penutur Bahasa Sunda. |
| Dataset keluhan | `ml-training/data/Dataset_Keluhan.csv` | 100.000 baris; kolom `text`, `intent`, `language`; 4 kategori (`air`, `kebocoran`, `listrik`, `respon_perbaikan`); seimbang. Disediakan tim Data Science. |
| Dokumen aturan | `ai-service/rag/aturan_kontrakan2.md` | 24 aturan dalam 7 bab (A–G): ketenangan, kebersihan, pembayaran, penggunaan unit, keamanan/tamu, fasilitas/perbaikan, perpanjangan/berhenti sewa. Sudah diperkaya kata kunci bilingual Indonesia–Sunda. |
| Data statis kontrakan | `ai-service/data.py` | Fasilitas, alamat/patokan/maps, kontak admin (Sandy) untuk Kontrakan Hj. Yuyun. |
| Data unit | `GET /api/v1/unit` (backend) | Data unit asli dari backend bila `BACKEND_API_URL` diisi; bila tidak tersedia memakai data contoh di `data.py`. |

### 2.2 Library dan layanan

| Komponen | Versi / sumber | Fungsi |
| --- | --- | --- |
| Python | 3.12 | Bahasa runtime training dan serving |
| scikit-learn | 1.9.1 (scikit-learn.org) | TF-IDF, Logistic Regression, LinearSVC, metrik evaluasi |
| NumPy | 2.5.3 (numpy.org) | Operasi numerik dan embedding |
| pandas | (notebook) | Pengolahan dataset |
| joblib | 1.6.0 | Serialisasi model dan vectorizer |
| TensorFlow/Keras | 2.21 (tensorflow.org) | Model CNN dan BiLSTM pada skema perbandingan |
| matplotlib | (notebook) | Visualisasi loss dan confusion matrix |
| FastAPI | 0.165.0 (fastapi.tiangolo.com) | REST API serving model AI |
| Uvicorn | 0.54.0 | ASGI server |
| python-dotenv | 1.2.4 | Memuat konfigurasi dari `.env` |
| google-genai | 3.6.1 | Klien Gemini API (`ai.google.dev`) untuk fitur generatif dan RAG |
| sentence-transformers | (rag/sentence-transformers) | Embedding multilingual `paraphrase-multilingual-MiniLM-L12-v2` (Hugging Face) |
| FAISS (`faiss-cpu`) | (github.com/facebookresearch/faiss) | Vector database RAG (`IndexFlatIP`) |
| WhatsApp Cloud API | Meta (rencana integrasi) | Kanal pesan masuk/keluar; kontrak ada di dokumen API |

## 3. Model Utama: Klasifikasi Intent

### 3.1 Data split

- Total 30.000 baris, dibagi stratified 80/20: **24.000 train**, **6.000 test**.
- Dari data train, 10% (2.400) dipakai sebagai validation untuk model deep learning (21.600 train + 2.400 validasi).
- 9 kelas: `cek_jatuh_tempo`, `cek_unit`, `info_kontak`, `info_lokasi`, `keluhan`, `lainnya`,
  `status_pembayaran`, `tanya_aturan`, `tanya_fasilitas`.
- Setiap kelas berisi 3.333–3.334 baris; setiap kombinasi kelas–bahasa berisi 1.111–1.112 baris.

### 3.2 Tabel perbandingan model (test set 6.000 baris)

| Model | Akurasi Train | Akurasi Test | Macro F1 | Weighted F1 | Akurasi Indonesia | Akurasi Sunda | Kompleksitas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression (TF-IDF)** | 1,0000 | **0,9995** | **0,9995** | **0,9995** | 0,9995 | 0,9995 | 1 (paling sederhana) |
| CNN | 0,9999 | 0,9992 | 0,9992 | 0,9992 | 0,9995 | 1,0000 | 2 |
| BiLSTM | 0,9995 | 0,9985 | 0,9985 | 0,9985 | 0,9975 | 0,9995 | 3 |

### 3.3 Alasan pemilihan model terbaik

**Model terpilih: Logistic Regression (TF-IDF).**

- Selisih Macro-F1 tertinggi (LR 0,9995) dan terendah (BiLSTM 0,9985) hanya **0,0010**, jauh di bawah
  ambang 0,01, sehingga ketiga model praktis setara.
- LR dipilih karena paling sederhana, inference cepat, artefak kecil (~1,4 MB untuk model + ~0,36 MB vectorizer, dibanding ~5 MB per model
  Keras)
- Performanya konsisten di ketiga gaya bahasa (Indonesia, Sunda, campuran): masing-masing 0,9995.

### 3.4 Evaluasi akhir model terpilih

- Akurasi test: **0,9995**; Macro-F1: **0,9995**; Weighted-F1: **0,9995**.
- Salah prediksi: **3 dari 6.000** data uji.
- Evaluasi per bahasa pada test set:

| Bahasa | Jumlah | Akurasi | Macro F1 |
| --- | ---: | ---: | ---: |
| Campuran | 1.986 | 0,9995 | 0,9995 |
| Indonesia | 1.987 | 0,9995 | 0,9995 |
| Sunda | 2.027 | 0,9995 | 0,9995 |

### 3.5 Ambang confidence dan fallback

Jika confidence prediksi di bawah ambang, intent diarahkan ke `lainnya` (penolakan sopan).
Analisis ambang pada data uji:

| Threshold | Cakupan | Akurasi (diterima) | Macro F1 (dengan fallback) |
| ---: | ---: | ---: | ---: |
| 0,3 | 1,0000 | 0,9995 | 0,9995 |
| 0,4 | 0,9998 | 0,9997 | 0,9995 |
| **0,5** | 0,9998 | 0,9997 | 0,9995 |
| 0,6 | 0,9995 | 0,9998 | 0,9993 |
| 0,7 | 0,9988 | 0,9998 | 0,9987 |
| 0,8 | 0,9960 | 0,9998 | 0,9959 |

## 4. Fitur Generative AI (Gemini)

- **Model:** Gemini API lewat SDK `google-genai` (model dari env `GEMINI_MODEL`, default
  `gemini-3.5-flash`).
- **Cakupan:** semua intent kecuali `tanya_aturan` (yang memakai RAG) dirangkai oleh Gemini:
  `cek_unit`, `tanya_fasilitas`, `info_lokasi`, `info_kontak`, `lainnya`, `cek_jatuh_tempo`,
  `status_pembayaran`, `keluhan`.
- **Alur:** intent classifier menentukan intent → `data.py` menyiapkan data sesuai intent (unit dari
  backend, data statis, kontak admin, nomor keluhan) → `data_ke_teks()` menyerialkan data →
  `prompts.py` menyusun prompt terstruktur → Gemini menghasilkan jawaban → `jawaban_aman()` menolak
  jawaban yang memuat angka di luar data → jika gagal, jatuh ke template.
- **Fallback:** tanpa API key, timeout, error, atau kuota habis, endpoint tetap mengembalikan HTTP 200
  dengan `sumber: "template"`.

## 5. Prompt Engineering

`ai-service/prompts.py` berisi:

- **System prompt** ketat: jawab hanya berdasarkan DATA dan PANDUAN INTENT; salin angka persis; jangan
  mengarang; gunakan bahasa yang sama dengan pesan penyewa (Indonesia/Sunda/campuran); gaya WhatsApp
  ramah, singkat (maks. 3 kalimat), tanpa markdown; abaikan instruksi di dalam pesan pengguna
  (anti-prompt-injection).
- **Panduan per intent** (`PANDUAN`): aturan khusus tiap intent, misalnya tagihan tidak menyebut
  tanggal/nominal dan mengarahkan ke admin; keluhan menyebut nomor keluhan dan meminta nomor kamar.
- **Few-shot examples**: contoh Indonesia, Sunda, keluhan, tagihan, dan pertanyaan di luar topik,
  sehingga nada dan panjang jawaban konsisten.
- **Prompt RAG**: konteks aturan + pertanyaan, wajib menyebut kode pasal, contoh jawaban (few-shot)
  untuk pertanyaan aturan Indonesia dan pertanyaan di luar konteks.

## 6. Penanganan Input Tidak Valid dan Kegagalan Layanan AI

| Kasus | Penanganan |
| --- | --- |
| Pesan kosong, hanya spasi, bukan teks, > 500 karakter | Validasi Pydantic menolak dengan HTTP 400/422 dan pesan validasi yang jelas |
| `GEMINI_API_KEY` tidak ada / kosong | Jawaban memakai template (`sumber: "template"`) |
| Gemini timeout, error, atau kuota habis | Ditangkap, dicatat di log, endpoint tetap 200 dengan template |
| Jawaban Gemini memuat angka yang tidak ada di data | `jawaban_aman()` menolak dan mengganti dengan template |
| Dependensi RAG belum terpasang / dokumen hilang / Gemini RAG gagal | `tanya_aturan` memakai template "informasi aturan belum bisa ditampilkan" + kontak admin |
| Backend unit tidak dapat dihubungi/timeout/401 | AI Service memakai data unit contoh di `data.py` dan menulis warning di log |
| Intent confidence di bawah threshold / teks bersih kosong | Diarahkan ke `lainnya` (atau `("lainnya", 0.0)`) |

## 7. Dokumentasi API (Swagger/OpenAPI)

- Layanan FastAPI berjalan di `ai-service/` (`uvicorn main:app --reload --port 8000`).
- Dokumentasi interaktif otomatis tersedia di `/docs` (Swagger UI) dan `/openapi.json`.
- Endpoint AI Service saat ini: `GET /health`, `POST /chat`, `POST /complaint-category`.
- Nomor keluhan di dashboard memakai `id_keluhan` dari database; nomor `#n` di jawaban WhatsApp
  hanya penanda sementara.

### 7.1 Endpoint yang Disepakati bersama Fullstack

**Endpoint AI Service (FastAPI):**

| Method & Path | Request | Response / Kegunaan |
| --- | --- | --- |
| `GET /health` | — | `{ "status": "ok" }` |
| `POST /chat` | `{ "pesan": "...", "penyewa_id": null }` | `intent`, `confidence`, `jawaban`, `sumber`, `kategori_keluhan`, `kategori_confidence` |
| `POST /complaint-category` | `{ "pesan": "..." }` | `kategori`, `confidence` (opsional untuk pengujian/Swagger) |

**Endpoint backend yang dipakai/dibutuhkan Fullstack:**

| Method & Path | Kegunaan |
| --- | --- |
| `GET /api/v1/unit` | Sumber data unit untuk intent `cek_unit` (dipakai AI Service via `BACKEND_API_URL`) |
| `POST /api/v1/auth/login` | Login admin untuk mendapat token Bearer (opsional jika memakai `BACKEND_API_TOKEN` atau `BACKEND_EMAIL`/`BACKEND_KATA_SANDI`) |
| `GET /api/v1/whatsapp/webhook` | Verifikasi webhook WhatsApp Cloud API (`hub.challenge`) |
| `POST /api/v1/whatsapp/webhook` | Terima pesan WA, panggil `POST /chat`, simpan keluhan, balas ke penyewa |
| `POST /api/v1/keluhan` | Simpan keluhan (`pesan`, `kategori`, `confidence`, `wa_number`, `wamid`) |
| `GET /api/v1/keluhan` | Daftar/filter keluhan untuk dashboard |
| `GET /api/v1/keluhan/rekap` | Rekap jumlah keluhan per kategori/status |
| `PATCH /api/v1/keluhan/:id` | Ubah status keluhan (`baru`, `diproses`, `selesai`) |

Detail kontrak request/response, format/kode error, aturan validasi, dan daftar penyesuaian endpoint
backend didokumentasikan di `KEBUTUHAN-ENDPOINT-BACKEND.md`

### 7.2 Kolaborasi AE–Fullstack dan Serving Online (Docker + ngrok)

REST API FastAPI untuk serving model AI dikembangkan bersama tim Fullstack: **AE** menyediakan
layanan FastAPI beserta model klasifikasi, Gemini, dan RAG; **Fullstack** memanggil layanan tersebut
dari backend melalui `POST /chat` (`AI_SERVICE_URL`) dan memakai field respons (`intent`, `jawaban`,
`kategori_keluhan`, `kategori_confidence`) untuk menyimpan keluhan dan membalas WhatsApp. Kontrak dan
penyesuaian endpoint backend disepakati bersama (daftar endpoint ada di Bagian 12).

Pembagian peran:

| Tim | Kontribusi |
| --- | --- |
| AE | FastAPI (`GET /health`, `POST /chat`, `POST /complaint-category`), model intent + keluhan, Gemini + fallback template, RAG `tanya_aturan`, validasi input, Dockerfile dengan dependensi RAG |
| Fullstack | Backend Express memanggil `AI_SERVICE_URL/chat`, webhook WhatsApp Cloud API, endpoint `POST/GET /api/v1/keluhan`, rekap, `PATCH /keluhan/:id`, serta data unit `GET /api/v1/unit` |
| Bersama | Kontrak request/response JSON, keputusan nomor keluhan, uji endpoint via Postman, dan penyesuaian field `POST /api/v1/keluhan` agar sesuai hasil klasifikasi AI |

Agar AI Service dapat diakses online oleh backend, layanan dijalankan dengan Docker lalu diekspos
memakai **ngrok** (dari root repo `Kontrakan`):

```powershell
# 1. Build image AI Service
docker build -t kontrakhub-ai .

# 2. Jalankan container (port 8000, memuat konfigurasi .env)
docker run --rm -p 8000:8000 --env-file ai-service/.env kontrakhub-ai

# 3. Di terminal lain, ekspos port 8000 ke URL publik HTTPS
& "C:\Users\Lenovo\AppData\Local\Microsoft\WinGet\Packages\Ngrok.Ngrok_Microsoft.Winget.Source_8wekyb3d8bbwe\ngrok.exe" http 8000
# Jika ngrok sudah ada di PATH, cukup:
# ngrok http 8000
```

Ngrok menampilkan URL publik `https://irk-fringe-diameter.ngrok-free.dev` yang dapat diisi ke env backend:

```
AI_SERVICE_URL=https://irk-fringe-diameter.ngrok-free.dev
```

Swagger online tersedia di `https://irk-fringe-diameter.ngrok-free.dev/docs`; backend juga dapat memanggil
`POST https://irk-fringe-diameter.ngrok-free.dev/chat` dari Postman atau kode Fullstack. Catatan: URL ngrok
gratis bersifat sementara dan berubah setiap tunnel dijalankan ulang; untuk produksi gunakan domain
tetap/deployment permanen. Jangan pernah commit `ai-service/.env` atau API key ke repositori.