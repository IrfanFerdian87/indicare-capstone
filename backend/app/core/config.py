"""INDICARE Backend API — konfigurasi.

Satu-satunya konfigurasi di tahap ini: lokasi file model.
Tidak ada database, tidak ada autentikasi (belum dikerjakan).
"""
import os
from pathlib import Path

# Root proyek = folder yang berisi backend/, ml/, docs/ (3 level di atas
# backend/app/core/). Jalur ini dipakai agar server tetap jalan baik
# dijalankan dari root proyek maupun dari folder backend/.
PROJECT_ROOT = Path(__file__).resolve().parents[3]

MODEL_PATH = Path(
    os.environ.get("INDICARE_MODEL_PATH", PROJECT_ROOT / "ml" / "models" / "random_forest_v2.pkl")
)

# Batas keyakinan: di bawah ini chatbot harus minta info lanjutan,
# bukan memaksakan jawaban. Dipilih dari distribusi max-probability
# model v1 pada dataset latih (n=2.265): median 0,747, tapi 47,3%
# baris berada di bawah 0,50 — jadi ambang 0,50 memang sering
# terpicu, sesuai kelemahan model v1 yang sudah diketahui.
LOW_CONFIDENCE_THRESHOLD = 0.50

MODEL_VERSION = "random_forest_v2"
