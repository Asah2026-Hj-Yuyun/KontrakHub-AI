## Model Tambahan (Side Quest): Klasifikasi Jenis Keluhan

### 1. Tujuan & Masalah yang Diselesaikan
Model tambahan ini berfungsi untuk mengklasifikasikan pesan penyewa yang terdeteksi sebagai intent `keluhan` ke dalam 4 kategori spesifik (**`air`**, **`kebocoran`**, **`listrik`**, dan **`respon_perbaikan`**). Dengan pengelompokan otomatis ini, pemilik kontrakan dapat memantau rekap masalah fasilitas secara terstruktur di dashboard admin.

### 2. Sumber Data & Preprocessing
* **Dataset:** `Dataset_Keluhan.csv` yang disusun oleh tim Data Science sebanyak **100.000 baris** tanpa duplikat, terbagi seimbang ke dalam 4 kelas (masing-masing 25.000 baris) dan 3 variasi bahasa (`indonesia`, `sunda`, dan `campuran`).
* **Pembagian Data:** 80% data latih (80.000 baris) dan 20% data uji (20.000 baris) menggunakan `stratify`.
* **Preprocessing:** Menggunakan fungsi `clean_text()` yang sama persis dengan tahap *serving* (normalisasi Unicode, penghapusan URL dan tanda baca, penggantian angka dengan token `angka`, *casefolding*, normalisasi *slangwords* Indonesia–Sunda, serta *stopword filtering*).

### 3. Perbandingan Model & Evaluasi
Seluruh model dilatih dari nol (*from scratch*) tanpa menggunakan *pretrained model* maupun AutoML. Berikut perbandingan performa pada 20.000 data uji:

| Model | Fitur | Accuracy | Macro-F1 | Keterangan |
| :--- | :--- | :---: | :---: | :--- |
| **TF-IDF + Logistic Regression** *(Terpilih)* | `ngram_range=(1, 2)`, `max_features=15000` | **1.0000** | **1.0000** | Cepat, ringan saat *inference*, dan mendukung `predict_proba` untuk nilai *confidence*. |
| **TF-IDF + Calibrated LinearSVC** | `ngram_range=(1, 2)`, `max_features=15000` | **1.0000** | **1.0000** | Performa setara, namun waktu *training* sedikit lebih lama karena proses kalibrasi probabilitas. |

#### Evaluasi Per Bahasa (Logistic Regression)
| Bahasa | Jumlah Data Uji | Macro-F1 |
| :--- | :---: | :---: |
| Bahasa Indonesia | 6.667 | **1.0000** |
| Bahasa Sunda | 6.667 | **1.0000** |
| Bahasa Campuran | 6.666 | **1.0000** |

> **Catatan Evaluasi:** Skor sempurna `1.0000` diperoleh karena dataset keluhan disusun secara terstruktur dengan pola kosakata spesifik per kategori. Untuk memastikan ketahanan pada input percakapan kasual di luar pola dataset, dilakukan pengujian manual kalimat pendek dalam Bahasa Indonesia dan Sunda dengan hasil prediksi tetap akurat.

### 4. Confusion Matrix
![Confusion Matrix Klasifikasi Jenis Keluhan](confusion_matrix_keluhan (beneran).png) 