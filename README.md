# KontrakHub AI Service — Dokumentasi Teknis & Tech Stack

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
