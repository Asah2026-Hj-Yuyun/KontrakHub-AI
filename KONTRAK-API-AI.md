# Kontrak Integrasi AI Service dengan Backend KontrakHub

Dokumen ini melengkapi `dokumen-api/README*.md` (backend Express + PostgreSQL) dengan kontrak API
`ai-service/` (FastAPI) dan daftar endpoint backend yang masih perlu dibuat.

## Alur integrasi

```
Pesan WhatsApp
  -> backend menerima pesan (webhook Cloud API)
  -> backend memanggil AI Service: POST /chat
       -> intent classifier (buatan sendiri)
       -> jika intent == "keluhan": model kategori keluhan ikut dipanggil
       -> jika intent == "tanya_aturan": RAG (FAISS + Gemini)
       -> intent lain: Gemini merangkai jawaban dari data + panduan intent
       -> Gemini gagal/tidak siap: fallback template
  -> backend menyimpan keluhan + kategori (jika intent keluhan)
  -> backend membalas lewat WhatsApp Cloud API
```

Prinsip: AI Service tidak mengakses database. Data unit diambil dari backend; data statis
(fasilitas, lokasi, kontak) tetap di `ai-service/data.py`.

## Kesimpulan endpoint

### A. Endpoint yang disediakan AI Service (sudah diimplementasikan)

| Method | Endpoint | Fungsi |
| --- | --- | --- |
| GET | `/health` | Cek layanan (`{ "status": "ok" }`) |
| POST | `/chat` | Alur utama chatbot (intent + jawaban; kategori keluhan menyertai respons) |
| POST | `/complaint-category` | Klasifikasi kategori keluhan saja (opsional, untuk pengujian/Swagger) |

### B. Endpoint backend yang dipakai / dibutuhkan

| Method & path | Status | Keterangan |
| --- | --- | --- |
| `GET /api/v1/unit` | **Sudah ada** (Bearer token) | Sumber data `cek_unit`. AI Service memanggilnya lewat `ai-service/backend.py` bila `BACKEND_API_URL` diisi, lalu memetakan `kode_unit`/`harga_per_bulan`/`status` ke bentuk internal. Tidak perlu endpoint `/api/v1/ai/unit` baru. |
| Data fasilitas, alamat, maps, kontak, jam layanan | **Tetap statis** | Tidak perlu endpoint baru. Isinya di `ai-service/data.py` (`FASILITAS`, `LOKASI`, `KONTAK`). |
| (1) `GET` + `POST /api/v1/whatsapp/webhook` | **Belum ada — wajib untuk chatbot otomatis** | Menerima pesan masuk Cloud API, memanggil `/chat`, lalu membalas penyewa. Berbeda dari `GET /api/v1/whatsapp/:jenis/:id`; lihat bagian "Soal WhatsApp" di bawah. |
| (2) `POST /api/v1/keluhan` | **Belum ada — minta Fullstack** | Menyimpan keluhan + kategori dari respons `/chat`. |
| (3) `GET /api/v1/keluhan?kategori=air&periode=YYYY-MM` | **Belum ada — minta Fullstack** | Daftar keluhan di dashboard admin. |
| (4) `GET /api/v1/keluhan/rekap?periode=YYYY-MM` | **Belum ada — minta Fullstack** | Rekap per kategori: `air`, `kebocoran`, `listrik`, `respon_perbaikan`, `tidak_jelas`. |
| (5) `PATCH /api/v1/keluhan/:id` | **Belum ada — disarankan** | Mengubah status keluhan (`baru` → `diproses` → `selesai`). |

Catatan: kontrak `POST /api/v1/keluhan` dan rekapnya bebas mengikuti gaya respons backend
(`{ sukses, pesan, data }`). AI Service tidak memanggilnya — backend yang membaca
`kategori_keluhan` / `kategori_confidence` dari `/chat` lalu menyimpannya.

### Konfigurasi integrasi unit di AI Service

Isi `ai-service/.env` (jangan commit):

```
BACKEND_API_URL=http://localhost:4000
# Pilih salah satu:
BACKEND_API_TOKEN=<token JWT yang sudah ada>
# atau login otomatis:
BACKEND_EMAIL=<akun pemilik/pengelola>
BACKEND_KATA_SANDI=<kata sandi>
```

- `GET /api/v1/unit` dipanggil saat ada intent `cek_unit`, memakai `Authorization: Bearer <token>`.
- Jika `BACKEND_API_TOKEN` kosong, AI Service login lewat `POST /api/v1/auth/login` dan menyimpan token
  di memori; token diperbarui otomatis sekali bila backend menjawab 401.
- Respons backend dipetakan otomatis: `kode_unit` (`KTR-02`) → `nomor` (`2`),
  `harga_per_bulan` → `harga`, `status` tetap. Field `tipe` dipakai bila backend mengirimnya; kalau
  tidak ada, jawaban tidak menampilkan tipe.
- Jika `BACKEND_API_URL` kosong atau backend gagal dihubungi/timeout, AI Service memakai data contoh
  `data.py` dan menulis warning di log (agar demo lokal tetap jalan).
- Timeout dapat diatur lewat `BACKEND_TIMEOUT` (detik, default 5).

### Permintaan ke Fullstack

Urutan pengerjaan: **webhook WA (1)** dan **simpan keluhan (2)** wajib agar chatbot berjalan otomatis;
sisanya untuk dashboard admin.

#### 1. Webhook WhatsApp Cloud API (wajib)

**`GET /api/v1/whatsapp/webhook` — verifikasi**

Meta mengirim query `hub.mode=subscribe`, `hub.verify_token=<token>`, `hub.challenge=<angka>`.
Cocokkan `hub.verify_token` dengan env backend `WA_VERIFY_TOKEN`; jika cocok balas `hub.challenge`
sebagai teks biasa (200), jika tidak balas 403.

**`POST /api/v1/whatsapp/webhook` — pesan masuk**

- Verifikasi header `X-Hub-Signature-256` memakai `WA_APP_SECRET` (HMAC SHA-256 dari body mentah).
- Balas `200` secepatnya, lalu proses pesan di latar belakang (jangan memanggil Gemini di request ini;
  Meta akan retry jika respons lambat).
- Bagian payload yang dipakai:

```json
{
  "entry": [{
    "changes": [{
      "value": {
        "metadata": { "phone_number_id": "..." },
        "messages": [{
          "from": "62812xxxx",
          "id": "wamid.XXXX",
          "type": "text",
          "text": { "body": "keran air mati dari pagi" }
        }]
      }
    }]
  }]
}
```

Langkah pemrosesan:

1. Ambil `messages[0]`; abaikan payload status pengiriman (tidak ada `messages`).
2. Proses hanya `type == "text"`. Tipe lain (gambar/audio/dokumen) diabaikan atau dibalas singkat
   bahwa bot hanya menerima teks.
3. Dedupe `message.id` (`wamid`): simpan dengan unique index, hentikan jika sudah pernah diproses.
4. Panggil AI Service: `POST {AI_SERVICE_URL}/chat` dengan
   `{ "pesan": "<text.body>", "penyewa_id": <opsional> }`.
5. Jika `intent == "keluhan"`, simpan lewat `POST /api/v1/keluhan` (bagian 2).
6. Kirim balasan memakai `jawaban` dari respons AI:

```http
POST https://graph.facebook.com/v<versi>/<WA_PHONE_NUMBER_ID>/messages
Authorization: Bearer <WA_ACCESS_TOKEN>
Content-Type: application/json
```

```json
{
  "messaging_product": "whatsapp",
  "to": "<messages[0].from>",
  "type": "text",
  "text": { "body": "<jawaban dari AI Service>" }
}
```

Env backend yang dibutuhkan: `WA_VERIFY_TOKEN`, `WA_APP_SECRET`, `WA_ACCESS_TOKEN`,
`WA_PHONE_NUMBER_ID`, `AI_SERVICE_URL`.

#### 2. Simpan keluhan (wajib)

**`POST /api/v1/keluhan`**

```json
{
  "pesan": "keran air mati dari pagi",
  "kategori": "air",
  "confidence": 0.9644,
  "penyewa_id": 12,
  "wa_number": "62812xxxx",
  "wamid": "wamid.XXXX"
}
```

- `kategori` diambil dari `kategori_keluhan` dan `confidence` dari `kategori_confidence` pada respons
  `/chat`. Jangan hardcode daftar kategori; nilainya dinamis dari model.
- `penyewa_id` dan `wa_number` opsional, diisi jika backend sudah memetakan pengirim.
- `wamid` sebaiknya unik agar retry Meta tidak membuat baris ganda.
- Status awal `baru`.

Contoh respons (bebas mengikuti gaya `{ sukses, pesan, data }` backend):

```json
{
  "sukses": true,
  "pesan": "Keluhan disimpan",
  "data": { "id": 101, "status": "baru", "created_at": "2026-12-19T10:00:00+07:00" }
}
```

#### 3. Daftar keluhan (dashboard)

**`GET /api/v1/keluhan?kategori=air&periode=2026-12&status=baru&page=1&limit=20`**

Semua filter opsional. `periode` berformat `YYYY-MM`.

```json
{
  "sukses": true,
  "data": [
    {
      "id": 101,
      "pesan": "keran air mati dari pagi",
      "kategori": "air",
      "confidence": 0.9644,
      "status": "baru",
      "penyewa_id": 12,
      "wa_number": "62812xxxx",
      "created_at": "2026-12-19T10:00:00+07:00"
    }
  ],
  "meta": { "page": 1, "limit": 20, "total": 1 }
}
```

#### 4. Rekap per kategori

**`GET /api/v1/keluhan/rekap?periode=2026-12`**

```json
{
  "sukses": true,
  "data": {
    "periode": "2026-12",
    "total": 24,
    "per_kategori": {
      "air": 9,
      "kebocoran": 5,
      "listrik": 4,
      "respon_perbaikan": 4,
      "tidak_jelas": 2
    }
  }
}
```

#### 5. Ubah status keluhan (disarankan)

**`PATCH /api/v1/keluhan/:id`**

```json
{ "status": "diproses" }
```

Status yang disepakati: `baru`, `diproses`, `selesai`. Berguna terutama untuk kategori
`respon_perbaikan` agar admin bisa menandai sudah ditindaklanjuti.

#### Keputusan: nomor keluhan

Jawaban AI menyebut nomor urut di memori (`no. #1`) yang **reset saat AI Service restart** dan tidak
sama dengan `id` database. Pilih salah satu:

- **A (paling sederhana, dipakai sekarang):** backend memakai `id` database di dashboard; nomor di
  jawaban WA hanya penanda sementara. Tidak ada perubahan di AI Service.
- **B (nomor konsisten):** backend membuat `id` lebih dulu, lalu mengirim `nomor_keluhan` opsional ke
  `POST /chat` agar jawaban AI memakai nomor database. Opsi ini **butuh perubahan kecil di AI Service**
  (belum diimplementasikan).

#### Yang tidak perlu diminta ke Fullstack

- `GET /api/v1/ai/unit` atau endpoint unit baru: `GET /api/v1/unit` yang ada sudah dipakai AI Service.
- Endpoint fasilitas/alamat/kontak/aturan: statis di `ai-service/data.py` dan RAG.
- Pencocokan nomor WhatsApp untuk tagihan: tidak dipakai.
- `POST /generate-reminder`: milik Fullstack, bukan AI Service.
- `POST /api/v1/complaint-category`: sudah disediakan AI Service (opsional untuk pengujian).

### C. Tidak dibutuhkan / tidak dikerjakan

- Pencocokan nomor WhatsApp: tidak dipakai. `cek_jatuh_tempo` dan `status_pembayaran` tidak memuat data
  tagihan pribadi; Gemini hanya menyampaikan bahwa info belum bisa dilihat lewat chat dan mengarahkan ke
  kontak admin (fallback: template `generator.jawaban_tagihan(kontak)`).
- `POST /generate-reminder`: bukan bagian AI Service; reminder dikerjakan Fullstack.
- `/risk` (Opsi B): tidak dibuat; Side Quest memakai Opsi A (klasifikasi keluhan).

## Gemini dan RAG

- **Semua intent memakai Gemini** untuk merangkai jawaban (kecuali `tanya_aturan` yang memakai jalur RAG
  tersendiri): `cek_unit`, `tanya_fasilitas`, `info_lokasi`, `info_kontak`, `lainnya`, `cek_jatuh_tempo`,
  `status_pembayaran`, `keluhan`. Prompt (`prompts.py`) memuat panduan per intent, few-shot, dan aturan
  membalas dengan bahasa yang sama (termasuk Sunda sopan). `jawaban_aman` tetap menolak angka yang tidak
  ada di data; jika ditolak atau Gemini gagal/timeout, jawaban otomatis memakai template.
- **`tanya_aturan` memakai RAG** (`ai-service/rag/rag.py`):
  - Dokumen: `ai-service/rag/aturan_kontrakan2.md`; satu chunk per bab `##`.
  - Embedding: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (env `RAG_EMBED_MODEL`).
  - Vector DB: FAISS `IndexFlatIP` (cosine, embedding dinormalisasi), `top_k=3`.
  - Generator: Gemini `gemini-3.5-flash-lite` (env `RAG_GEMINI_MODEL`), prompt meminta menyebut pasal.
  - Indeks dimuat malas (lazy) saat `tanya_aturan` pertama diterima, lalu disimpan di memori.
  - Dependensi terpisah: `pip install -r rag/requirements_rag.txt` (`sentence-transformers`, `faiss-cpu`,
    `google-genai`, `python-dotenv`, `numpy`). Dockerfile sudah memasang keduanya.
  - Jika dependensi belum terpasang, dokumen tidak ada, API key kosong, atau Gemini gagal, jawaban jatuh
    ke template "informasi aturan belum bisa ditampilkan" dengan `sumber: "template"`.
- Variabel `.env` terkait: `GEMINI_API_KEY` (atau `GOOGLE_API_KEY`), `GEMINI_MODEL` (jawaban umum),
  `RAG_GEMINI_MODEL`, `RAG_EMBED_MODEL`.

## Soal WhatsApp: `GET /api/v1/whatsapp/:jenis/:id` vs webhook

Keduanya **berbeda dan tidak saling menggantikan**:

| | `GET /api/v1/whatsapp/:jenis/:id` (sudah ada) | Webhook pesan masuk (belum ada) |
| --- | --- | --- |
| Arah | Keluar, dibuat admin | Masuk, dari pengguna |
| Fungsi | Membuat teks + URL Click-to-Chat (`wa.me`) untuk pembayaran / masa sewa / kondisi unit; admin membuka lalu mengirim sendiri | Menerima payload WhatsApp Cloud API saat penyewa mengirim pesan |
| Memanggil AI | Tidak | Ya, harus memanggil `POST /chat` |
| Otomatis | Tidak (manual oleh admin) | Ya (bot membalas otomatis) |

Jadi `GET /api/v1/whatsapp/:jenis/:id` **bukan** pengganti webhook. Nama/path webhook bebas
(tidak harus sama dengan yang diusulkan); yang penting: method `POST`, menerima payload Cloud API,
membalas 200 cepat, lalu memproses pesan di latar belakang. Jika tim memilih tetap Click-to-Chat saja,
chatbot WhatsApp tidak akan berjalan otomatis — AI Service hanya bisa diuji lewat Swagger/Postman.

Kontrak webhook lengkap (verifikasi `GET`, payload `POST`, dedupe `wamid`, verifikasi signature, dan
cara membalas lewat Graph API) ada di bagian **"Permintaan ke Fullstack" poin 1**.

## Detail endpoint AI Service

Base URL lokal: `http://localhost:8000` (jalankan `uvicorn main:app --reload --port 8000` dari folder
`ai-service/`). Swagger otomatis di `/docs`.

### POST /chat

Request:

```json
{ "pesan": "keran airnya rusak", "penyewa_id": 12 }
```

`penyewa_id` opsional dan tidak dipakai (dipertahankan agar kontrak dengan backend tidak berubah).

Response untuk intent keluhan:

```json
{
  "intent": "keluhan",
  "confidence": 0.6017,
  "jawaban": "Terima kasih, keluhan Anda sudah kami catat (no. #1) ...",
  "sumber": "template",
  "kategori_keluhan": "air",
  "kategori_confidence": 0.9644
}
```

Response untuk intent lain: `kategori_keluhan` dan `kategori_confidence` bernilai `null`.

- `sumber`: `"gemini"` atau `"template"`. Jika Gemini gagal/kuota habis, endpoint tetap 200 dengan
  `sumber: "template"`.
- Jawaban Gemini yang memuat angka di luar data ditolak dan diganti template (berlaku untuk jawaban
  umum; jawaban RAG tidak memakai pemeriksaan angka ini, melainkan dibatasi oleh konteks aturan).
- `cek_jatuh_tempo` / `status_pembayaran` memakai Gemini seperti intent lain, tanpa data tagihan
  pribadi; fallback-nya template `jawaban_tagihan`.
- Permintaan `tanya_aturan` pertama bisa lambat karena model embedding RAG dimuat (dan diunduh) saat itu;
  setelah siap, indeks tetap di memori sampai service di-restart.
- Nomor keluhan (`no. #1`) hanya nomor urut di memori dan reset saat service restart; penyimpanan
  keluhan dilakukan backend.

### POST /complaint-category

Request: `{ "pesan": "lampu teras mati total, bau hangus" }` (1-500 karakter, tidak boleh kosong).

Response:

```json
{ "kategori": "listrik", "confidence": 0.9264 }
```

Kategori mengikuti model yang sudah dilatih: `air`, `kebocoran`, `listrik`, `respon_perbaikan`,
dengan fallback `tidak_jelas` jika confidence di bawah `KELUHAN_THRESHOLD` (env) atau `threshold`
di `config.json`.

### Kode error AI Service

| Kode | Arti |
| --- | --- |
| 400/422 | Input kosong, bukan teks, atau lebih dari 500 karakter |
| 429 / 503 | Saat ini tidak dikembalikan: kegagalan/kuota Gemini selalu jatuh ke template (200, `sumber: "template"`) |

## Kondisi saat endpoint backend belum dibuat

- `tanya_fasilitas`, `info_lokasi`, `info_kontak` memakai data statis di `ai-service/data.py` (sudah berisi
  data Kontrakan Hj. Yuyun: fasilitas, alamat, dan kontak Sandy).
- `cek_unit` sudah memakai `GET /api/v1/unit` bila `BACKEND_API_URL` diisi. Tanpanya (atau saat backend
  mati), AI Service memakai data contoh `data.py`; bentuk backend (`kode_unit`, `harga_per_bulan`,
  `status`, tanpa `tipe`) sudah dipetakan otomatis dan tipe tidak ditampilkan.
- `tanya_aturan` sudah memakai RAG; pastikan `pip install -r ai-service/rag/requirements_rag.txt` sudah
  dijalankan agar tidak jatuh ke template "belum tersedia".
- Keluhan belum tersimpan di database: backend cukup membaca `kategori_keluhan` dan
  `kategori_confidence` dari respons `/chat` lalu menyimpannya lewat `POST /api/v1/keluhan`.
