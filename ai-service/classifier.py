import json
import os
from pathlib import Path

import joblib

from preprocessing import clean_text

FOLDER = Path(__file__).resolve().parent / "artifacts" / "intent"
FOLDER_KELUHAN = Path(__file__).resolve().parent / "artifacts" / "keluhan"

class IntentClassifier:
    def __init__(self, folder=FOLDER):
        try:
            config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
            self.vectorizer = joblib.load(folder / "tfidf_vectorizer.joblib")
            self.model = joblib.load(folder / "logreg.joblib")
            self.label_encoder = joblib.load(folder / "label_encoder.joblib")
        except FileNotFoundError as error:
            raise SystemExit(f"Artefak model tidak lengkap di {folder} : {error}. ")
        self.threshold = float(os.getenv("INTENT_THRESHOLD", config.get("threshold", 0.5)))

    def predict(self, pesan):
        teks_bersih = clean_text(pesan)
        if not teks_bersih:
            return "lainnya", 0.0
        
        angka_teks = self.vectorizer.transform([teks_bersih])
        peluang = self.model.predict_proba(angka_teks)[0]

        posisi = int(peluang.argmax())
        nomor_kelas = int(self.model.classes_[posisi])
        intent = str(self.label_encoder.classes_[nomor_kelas])
        confidence = float(peluang[posisi])

        if confidence < self.threshold:
            intent = "lainnya"
        return intent, round(confidence, 4)


class KeluhanClassifier:
    def __init__(self, folder=FOLDER_KELUHAN):
        try:
            self.config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
            self.vectorizer = joblib.load(folder / "tfidf_keluhan.joblib")
            self.model = joblib.load(folder / "model_keluhan.joblib")
            self.label_encoder = joblib.load(folder / "label_encoder_keluhan.joblib")
        except FileNotFoundError as error:
            raise SystemExit(f"Artefak model keluhan tidak lengkap di {folder} : {error}. ")
        self.threshold = float(os.getenv("KELUHAN_THRESHOLD", self.config.get("threshold", 0.5)))
        self.fallback = self.config.get("fallback_kategori", "tidak_jelas")

    def predict(self, pesan):
        teks_bersih = clean_text(pesan)
        if not teks_bersih:
            return self.fallback, 0.0

        angka_teks = self.vectorizer.transform([teks_bersih])
        peluang = self.model.predict_proba(angka_teks)[0]

        posisi = int(peluang.argmax())
        nomor_kelas = int(self.model.classes_[posisi])
        kategori = str(self.label_encoder.classes_[nomor_kelas])
        confidence = float(peluang[posisi])

        if confidence < self.threshold:
            kategori = self.fallback
        return kategori, round(confidence, 4)