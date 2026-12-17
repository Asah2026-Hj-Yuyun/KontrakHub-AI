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
       -> intent lain dijawab memakai data (Gemini / template)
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
| (3) `POST /api/v1/keluhan` | **Belum ada — minta Fullstack** | `{ "pesan": "...", "kategori": "air", "confidence": 0.96 }` untuk menyimpan keluhan + kategori dari respons `/chat`. |
| (4) `GET /api/v1/keluhan?kategori=air&periode=YYYY-MM` | **Belum ada — minta Fullstack** | Daftar keluhan di dashboard admin. |
| (4) `GET /api/v1/keluhan/rekap?periode=YYYY-MM` | **Belum ada — minta Fullstack** | Rekap per kategori: `air`, `kebocoran`, `listrik`, `respon_perbaikan`, `tidak_jelas`. |
| (5) Webhook pesan WhatsApp masuk | **Belum ada — perlu keputusan** | Berbeda dari `GET /api/v1/whatsapp/:jenis/:id`; lihat bagian "Soal WhatsApp" di bawah. |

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

1. **(3)** Buat `POST /api/v1/keluhan` untuk menyimpan `pesan`, `kategori`, dan `confidence`
   yang dikirim backend dari respons `/chat`.
2. **(4)** Buat `GET /api/v1/keluhan` dan `GET /api/v1/keluhan/rekap` untuk dashboard admin
   (rekap per kategori + filter periode).
3. **(5)** Putuskan apakah memakai webhook pesan masuk WhatsApp Cloud API. Jika ya, sediakan endpoint
   `POST` yang menerima payload Cloud API, membalas 200 cepat, memanggil `/chat` di latar belakang,
   menyimpan keluhan, lalu membalas penyewa. Endpoint `GET /api/v1/whatsapp/:jenis/:id` yang ada
   **bukan** webhook (lihat bagian berikut).

### C. Tidak dibutuhkan / tidak dikerjakan

- Pencocokan nomor WhatsApp: tidak dipakai. `cek_jatuh_tempo` dan `status_pembayaran` dijawab umum
  oleh `generator.jawaban_tagihan(kontak)` (template, tanpa data pribadi).
- `POST /generate-reminder`: bukan bagian AI Service; reminder dikerjakan Fullstack.
- `/risk` (Opsi B): tidak dibuat; Side Quest memakai Opsi A (klasifikasi keluhan).
- RAG `tanya_aturan`: belum dikerjakan; sementara dijawab template "belum tersedia".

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
- Jawaban Gemini yang memuat angka di luar data ditolak dan diganti template.
- `cek_jatuh_tempo` / `status_pembayaran` selalu memakai template `jawaban_tagihan`.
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

- `tanya_fasilitas`, `info_lokasi`, `info_kontak` memakai data statis di `ai-service/data.py`.
- `cek_unit` sudah memakai `GET /api/v1/unit` bila `BACKEND_API_URL` diisi. Tanpanya (atau saat backend
  mati), AI Service memakai data contoh `data.py`; bentuk backend (`kode_unit`, `harga_per_bulan`,
  `status`, tanpa `tipe`) sudah dipetakan otomatis dan tipe tidak ditampilkan.
- Keluhan belum tersimpan di database: backend cukup membaca `kategori_keluhan` dan
  `kategori_confidence` dari respons `/chat` lalu menyimpannya lewat `POST /api/v1/keluhan`.
