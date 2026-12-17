import os
import faiss
import numpy as np
from dotenv import load_dotenv
from google import genai
from sentence_transformers import SentenceTransformer

# 1. Load API Key secara aman dari file .env / environment variable
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY belum diatur di file .env atau environment variable.")

client = genai.Client(api_key=api_key)

# 2. Baca dokumen aturan dari aturan_kontrakan2.md
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ATURAN_PATH = os.path.join(BASE_DIR, "aturan_kontrakan.md")

with open(ATURAN_PATH, "r", encoding="utf-8") as f:
    teks_aturan = f.read()

# 3. Chunking per bab (memotong berdasarkan tanda '## ')
chunks = ["## " + bagian.strip() for bagian in teks_aturan.split("## ") if bagian.strip()]

# 4. Ubah setiap potongan teks menjadi vektor angka (Embedding Multilingual)
embed_model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
embeddings = embed_model.encode(chunks, normalize_embeddings=True)

# 5. Simpan ke FAISS Vector Database
dimension = embeddings.shape[1]
index = faiss.IndexFlatIP(dimension)
index.add(np.array(embeddings, dtype="float32"))


def jawab_aturan(pertanyaan: str, top_k: int = 3):
    # Langkah A: Cari top_k bab aturan yang paling relevan di FAISS
    q_emb = embed_model.encode([pertanyaan], normalize_embeddings=True)
    skor, indeks = index.search(np.array(q_emb, dtype="float32"), top_k)

    konteks_ditemukan = "\n\n".join([chunks[i] for i in indeks[0]])

    # Langkah B: Susun prompt terstruktur + few-shot agar konsisten & tidak mengarang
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
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )
    return response.text, indeks[0], skor[0]


if __name__ == "__main__":
    # Tes cepat saat file rag.py dijalankan langsung
    contoh_tanya = "Kak boleh bawa kucing peliharaan ke kontrakan nggak?"
    jawaban, _, _ = jawab_aturan(contoh_tanya)
    print(f"Tanya   : {contoh_tanya}")
    print(f"Jawaban : {jawaban}")