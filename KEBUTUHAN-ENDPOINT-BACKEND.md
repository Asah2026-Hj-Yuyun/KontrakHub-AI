# Kebutuhan Endpoint Backend untuk AI Service

Dokumen ini berisi daftar endpoint backend yang dibutuhkan oleh fitur AI **Kontrakan Cerdas**.
Tujuannya agar tim Fullstack punya satu acuan kontrak (request dan response JSON) yang jelas.
AI Service tidak mengakses database; data unit, penyimpanan keluhan, dan webhook WhatsApp
dikerjakan oleh backend.

- Base URL backend lokal: `http://localhost:4000`
- Base URL AI Service lokal: `http://localhost:8000`
- Format respons backend: `{ "sukses": true, "pesan": "...", "data": ... }`

---

## Ringkasan endpoint

### Endpoint backend

| No | Method & Path | Kebutuhan | Kegunaan |
| --- | --- | --- | --- |
| 1 | `GET /api/v1/unit` | Wajib | Sumber data unit untuk intent `cek_unit` (dipakai AI Service) |
| 2 | `POST /api/v1/auth/login` | Pendukung | Login admin untuk memperoleh token Bearer |
| 3 | `GET /api/v1/whatsapp/webhook` | Wajib | Verifikasi webhook Meta |
| 4 | `POST /api/v1/whatsapp/webhook` | Wajib | Terima pesan WA, panggil AI, balas ke penyewa |
| 5 | `POST /api/v1/keluhan` | Wajib | Simpan keluhan hasil dari chatbot |
| 6 | `GET /api/v1/keluhan` | Dashboard | Daftar keluhan |
| 7 | `GET /api/v1/keluhan/rekap` | Dashboard | Rekap jumlah per kategori/status |
| 8 | `PATCH /api/v1/keluhan/:id` | Dashboard | Ubah status tindak lanjut keluhan |

### Endpoint AI Service

| No | Method & Path | Kegunaan |
| --- | --- | --- |
| 1 | `GET /health` | Cek layanan (`{ "status": "ok" }`) |
| 2 | `POST /chat` | Intent classifier + jawaban chatbot |
| 3 | `POST /complaint-category` | Klasifikasi kategori keluhan |

Tidak perlu dibuat backend: endpoint unit baru (`GET /api/v1/unit` yang ada sudah dipakai),
endpoint fasilitas/lokasi/kontak/aturan, pencocokan nomor WA untuk tagihan,
`POST /generate-reminder`, dan `POST /api/v1/complaint-category` (sudah disediakan AI Service).

Format error backend (contoh):

```json
{ "sukses": false, "pesan": "Data tidak valid", "data": null }
```

| Kode | Kapan |
| --- | --- |
| 400 / 422 | Body/query tidak valid atau field wajib kosong |
| 401 | Token tidak ada/tidak valid (khusus endpoint ber-auth) |
| 403 | Signature webhook tidak valid atau `hub.verify_token` salah |
| 404 | `id` keluhan tidak ditemukan |
| 500 | Kesalahan internal backend |

---

## Endpoint AI Service yang Dipakai Backend

Backend memanggil endpoint berikut pada AI Service.

### `GET /health`

Response:

```json
{ "status": "ok" }
```

### `POST /chat`

Request:

```json
{
  "pesan": "keran air mati dari pagi",
  "penyewa_id": 12
}
```

- `pesan`: wajib, 1–500 karakter.
- `penyewa_id`: opsional (boleh tidak dikirim).

Response jika intent `keluhan`:

```json
{
  "intent": "keluhan",
  "confidence": 0.9123,
  "jawaban": "Terima kasih, keluhan Anda sudah kami catat (no. #1). Admin akan menindaklanjuti.",
  "sumber": "gemini",
  "kategori_keluhan": "air",
  "kategori_confidence": 0.9644
}
```

Response jika intent lain (`cek_unit`, `tanya_fasilitas`, `info_lokasi`, `info_kontak`,
`tanya_aturan`, `cek_jatuh_tempo`, `status_pembayaran`, `lainnya`):

```json
{
  "intent": "info_lokasi",
  "confidence": 0.9982,
  "jawaban": "Kontrakan Hj. Yuyun beralamat di ...",
  "sumber": "gemini",
  "kategori_keluhan": null,
  "kategori_confidence": null
}
```

Catatan:

- `kategori_keluhan` hanya terisi jika `intent == "keluhan"`. Nilainya salah satu dari
  `air`, `kebocoran`, `listrik`, `respon_perbaikan`, `tidak_jelas`.
- `sumber` bernilai `"gemini"` atau `"template"`; kegagalan Gemini tetap menghasilkan HTTP 200.
- `jawaban` dipakai apa adanya sebagai isi balasan WhatsApp.

`POST /complaint-category` tersedia di AI Service untuk klasifikasi kategori keluhan:

```json
{ "kategori": "listrik", "confidence": 0.9264 }
```

---

## 1. `GET /api/v1/unit` — data unit

Dipakai AI Service saat intent `cek_unit` untuk mengambil daftar unit dan harganya.

Request:

```http
GET /api/v1/unit
Authorization: Bearer <token>
```

Respons (contoh):

```json
{
  "sukses": true,
  "pesan": "Berhasil",
  "data": [
    {
      "id_unit": 1,
      "kode_unit": "KTR-01",
      "harga_per_bulan": 850000,
      "status": "kosong"
    },
    {
      "id_unit": 2,
      "kode_unit": "KTR-02",
      "harga_per_bulan": 700000,
      "status": "kosong"
    }
  ]
}
```

Pemetaan di AI Service (`ai-service/backend.py`):

- `kode_unit` (`KTR-02`) → `nomor` (`2`, diambil angka dari kode).
- `harga_per_bulan` → `harga` (nominal per bulan).
- `status` dipakai apa adanya dan ditampilkan di jawaban.
- Token diambil dari env `BACKEND_API_TOKEN`; jika kosong, AI Service login lewat
  `POST /api/v1/auth/login` memakai `BACKEND_EMAIL`/`BACKEND_KATA_SANDI`.

Catatan: endpoint CRUD unit lain (`GET /api/v1/unit/:id`, `POST /api/v1/unit`,
`PUT /api/v1/unit/:id`, `DELETE /api/v1/unit/:id`) berada di ranah dashboard backend dan tidak
dipanggil AI Service.

---

## 2. `POST /api/v1/auth/login` — login admin

Dipakai AI Service untuk mendapatkan token Bearer jika `BACKEND_API_TOKEN` tidak diisi.

Request:

```json
{
  "email": "pemilik@gmail.com",
  "kata_sandi": "pemilik123"
}
```

Response:

```json
{
  "sukses": true,
  "pesan": "Berhasil",
  "data": {
    "token": "<JWT>"
  }
}
```

---

## 3. `GET /api/v1/whatsapp/webhook` — verifikasi Meta

Meta mengirim query string:

```
GET /api/v1/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=kontrakhub-verify&hub.challenge=12345
```

Aturan:

- Bandingkan `hub.verify_token` dengan env `WA_VERIFY_TOKEN`.
- Jika cocok: balas `hub.challenge` sebagai teks biasa dengan HTTP 200.
- Jika tidak cocok: HTTP 403.

Contoh respons sukses (HTTP 200, `Content-Type: text/plain`):

```
12345
```

---

## 4. `POST /api/v1/whatsapp/webhook` — pesan masuk

Request dari Meta (contoh payload teks):

```json
{
  "entry": [
    {
      "changes": [
        {
          "value": {
            "metadata": { "phone_number_id": "1234567890" },
            "messages": [
              {
                "from": "6281200000001",
                "id": "wamid.ABC123",
                "type": "text",
                "text": { "body": "keran air mati dari pagi" }
              }
            ]
          }
        }
      ]
    }
  ]
}
```

Yang harus dilakukan backend:

1. Verifikasi header `X-Hub-Signature-256` dengan `WA_APP_SECRET` (HMAC SHA-256 dari body mentah).
   Tidak valid → HTTP 403.
2. Balas cepat ke Meta, lalu proses di latar belakang:

```json
{ "sukses": true, "pesan": "Diterima", "data": null }
```

3. Ambil `entry[0].changes[0].value.messages[0]`. Abaikan payload status (tidak ada `messages`).
4. Proses hanya `type == "text"`. Tipe lain diabaikan.
5. Dedupe `message.id` (`wamid`) dengan unique index. Jika sudah pernah diproses, hentikan.
6. Panggil AI Service:

```http
POST {AI_SERVICE_URL}/chat
Content-Type: application/json
```

```json
{
  "pesan": "keran air mati dari pagi",
  "penyewa_id": 12
}
```

7. Jika `intent == "keluhan"`, simpan lewat `POST /api/v1/keluhan` (bagian 5).
8. Kirim `jawaban` dari AI ke pengirim lewat WhatsApp Cloud API:

```http
POST https://graph.facebook.com/v<versi>/<WA_PHONE_NUMBER_ID>/messages
Authorization: Bearer <WA_ACCESS_TOKEN>
Content-Type: application/json
```

```json
{
  "messaging_product": "whatsapp",
  "to": "6281200000001",
  "type": "text",
  "text": { "body": "<jawaban dari AI Service>" }
}
```

Env backend yang dibutuhkan:

```
AI_SERVICE_URL=http://localhost:8000
WA_VERIFY_TOKEN=kontrakhub-verify
WA_APP_SECRET=<app secret Meta>
WA_ACCESS_TOKEN=<access token Meta>
WA_PHONE_NUMBER_ID=<phone number id Meta>
```

---

## 5. `POST /api/v1/keluhan` — simpan keluhan

Dipanggil backend sendiri setelah `POST /chat` mengembalikan `intent == "keluhan"`.

Request:

```json
{
  "pesan": "keran air mati dari pagi",
  "kategori": "air",
  "confidence": 0.9644,
  "wa_number": "6281200000001",
  "wamid": "wamid.ABC123",
  "penyewa_id": null,
  "unit_id": null,
  "judul": null,
  "deskripsi": null,
  "tingkat_urgensi": null
}
```

Keterangan field:

| Field | Wajib | Sumber | Catatan |
| --- | --- | --- | --- |
| `pesan` | Ya | `text.body` WA | Teks asli keluhan |
| `kategori` | Ya | `kategori_keluhan` dari `/chat` | Simpan apa adanya; jangan di-default `"lainnya"` |
| `confidence` | Ya | `kategori_confidence` dari `/chat` | Angka 0–1 |
| `wa_number` | Disarankan | `messages[0].from` | Nomor pengirim |
| `wamid` | Disarankan | `messages[0].id` | Unik, untuk mencegah duplikat retry Meta |
| `penyewa_id` | Opsional | Database backend | Boleh `null` jika belum terpetakan |
| `unit_id` | Opsional | Database backend | Boleh `null` jika belum diketahui |
| `judul` | Opsional | Backend | Jika kosong, backend boleh membuat dari `pesan` |
| `deskripsi` | Opsional | Backend | Jika kosong, default ke `pesan` |
| `tingkat_urgensi` | Opsional | Backend | Mis. `rendah` / `sedang` / `tinggi` |

Aturan:

- Status awal selalu `baru`.
- Keluhan dari nomor WA yang belum terdaftar tetap harus bisa disimpan (`penyewa_id`/`unit_id` boleh `null`).
- Jika `wamid` sudah ada, jangan buat baris ganda.

Response (HTTP 201 atau 200):

```json
{
  "sukses": true,
  "pesan": "Keluhan disimpan",
  "data": {
    "id_keluhan": 1,
    "unit_id": null,
    "penyewa_id": null,
    "judul": "Keran air mati dari pagi",
    "deskripsi": "keran air mati dari pagi",
    "kategori": "air",
    "confidence": 0.9644,
    "tingkat_urgensi": null,
    "status": "baru",
    "tanggung_jawab": null,
    "dilaporkan_pada": "2026-12-20T00:01:08.835Z",
    "selesai_pada": null,
    "catatan": null
  }
}
```

---

## 6. `GET /api/v1/keluhan` — daftar keluhan

Query parameter (semua opsional):

```
GET /api/v1/keluhan?kategori=air&periode=2026-12&status=baru&page=1&limit=20
```

- `kategori`: `air` | `kebocoran` | `listrik` | `respon_perbaikan` | `tidak_jelas`
- `periode`: format `YYYY-MM`
- `status`: `baru` | `diproses` | `selesai`

Response:

```json
{
  "sukses": true,
  "pesan": "Berhasil",
  "data": [
    {
      "id_keluhan": 1,
      "unit_id": null,
      "penyewa_id": null,
      "judul": "Keran air mati dari pagi",
      "deskripsi": "keran air mati dari pagi",
      "kategori": "air",
      "confidence": 0.9644,
      "tingkat_urgensi": null,
      "status": "baru",
      "tanggung_jawab": null,
      "dilaporkan_pada": "2026-12-20T00:01:08.835Z",
      "selesai_pada": null,
      "catatan": null
    }
  ],
  "meta": { "page": 1, "limit": 20, "total": 1 }
}
```

---

## 7. `GET /api/v1/keluhan/rekap` — rekap keluhan

Query parameter opsional:

```
GET /api/v1/keluhan/rekap?periode=2026-12
```

Response:

```json
{
  "sukses": true,
  "pesan": "Berhasil",
  "data": {
    "periode": "2026-12",
    "total": 24,
    "per_kategori": [
      { "kategori": "air", "jumlah": 9 },
      { "kategori": "kebocoran", "jumlah": 5 },
      { "kategori": "listrik", "jumlah": 4 },
      { "kategori": "respon_perbaikan", "jumlah": 4 },
      { "kategori": "tidak_jelas", "jumlah": 2 }
    ],
    "per_status": [
      { "status": "baru", "jumlah": 20 },
      { "status": "diproses", "jumlah": 3 },
      { "status": "selesai", "jumlah": 1 }
    ],
    "aktif_mendesak": []
  }
}
```

Respons memakai bentuk `per_status`, `per_kategori`, dan `aktif_mendesak` seperti contoh di atas.
Field `kategori` pada rekap diambil dari field `kategori` keluhan yang disimpan dari hasil klasifikasi
AI.

---

## 8. `PATCH /api/v1/keluhan/:id` — ubah status keluhan

Request:

```json
{
  "status": "selesai",
  "tanggung_jawab": "pemilik",
  "catatan": "Pipa sudah diganti"
}
```

- `status`: `baru` | `diproses` | `selesai`
- `tanggung_jawab` dan `catatan`: opsional
- Saat `status` menjadi `selesai`, isi `selesai_pada` otomatis.

Response:

```json
{
  "sukses": true,
  "pesan": "Berhasil",
  "data": {
    "id_keluhan": 1,
    "kategori": "air",
    "status": "selesai",
    "tanggung_jawab": "pemilik",
    "dilaporkan_pada": "2026-12-20T00:01:08.835Z",
    "selesai_pada": "2026-12-20T00:25:43.429Z",
    "catatan": "Pipa sudah diganti"
  }
}
```

