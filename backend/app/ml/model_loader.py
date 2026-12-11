"""INDICARE Backend API — model loader.

Memuat random_forest_v1.pkl SEKALI saat startup dan menyimpannya di
memori. Tidak ada training di dalam request.
"""
import joblib
import numpy as np

from app.core.config import MODEL_PATH, MODEL_VERSION


class ModelStore:
    """Wadah tunggal untuk model yang sudah dimuat."""

    def __init__(self) -> None:
        self._bundle = None
        self.model = None
        self.features: list[str] = []
        self.classes: list[str] = []

    def load(self) -> None:
        bundle = joblib.load(MODEL_PATH)
        self._bundle = bundle
        self.model = bundle["model"]
        self.features = list(bundle["features"])
        # Urutan kelas HARUS dari model.classes_ (urutan kolom
        # predict_proba, alfabetis), bukan dari bundle["classes"].
        # Bundle v1 menyimpan classes dalam urutan lain sehingga backend
        # sempat memasangkan probabilitas NO_INTERNET <-> GANGGUAN
        # secara tertukar (ditemukan & diperbaiki di Tahap 5).
        self.classes = [str(c) for c in self.model.classes_]

    @property
    def loaded(self) -> bool:
        return self.model is not None

    def predict(self, feature_vector: list[int]) -> tuple[str, dict[str, float]]:
        """Kembalikan (kelas prediksi, probabilitas per kelas)."""
        x = np.array([feature_vector], dtype=int)
        proba = self.model.predict_proba(x)[0]
        proba_by_class = {
            cls: round(float(p), 4)
            for cls, p in zip(self.classes, proba)
        }
        predicted = max(proba_by_class, key=proba_by_class.get)
        return predicted, proba_by_class


# Satu instance untuk seluruh proses server.
model_store = ModelStore()


def get_model_version() -> str:
    return MODEL_VERSION
