import json
import os
from pathlib import Path

import joblib

from preprocessing import clean_text

FOLDER = Path(__file__).resolve().parent / "artifacts" / "intent"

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