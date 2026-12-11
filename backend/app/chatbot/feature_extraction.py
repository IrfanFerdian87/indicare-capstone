"""INDICARE Backend API — ekstraksi fitur dari teks keluhan.

Memakai ulang aturan Tahap 3 + Tahap 5 persis sama (ml/preprocessing.py,
fungsi extract_features): 13 fitur keyword biner dari teks SUMMARY.
Tidak ada fitur dari SYMPTOM, tidak ada fitur dari data teknisi /
penyebab final / PII.

Aturan (regex, case-insensitive, teks dinormalisasi jadi huruf kecil dulu):
- v1 (Tahap 3): f_no_internet, f_slow, f_unstable, f_device, f_los,
  f_cable_physical, f_voice_issue.
- v2 (Tahap 5): + f_device_old (usang/jadul/lama/obsolete), f_device_replace
  (ganti/perbarui/pergantian/upgrade), f_device_broken (rusak/error),
  f_no_signal, f_buffering, f_power.
"""
import sys
from pathlib import Path

try:
    from ml.preprocessing import FEATURE_COLUMNS, extract_features
except ImportError:  # server dijalankan dari folder backend/
    PROJECT_ROOT = Path(__file__).resolve().parents[3]
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    from ml.preprocessing import FEATURE_COLUMNS, extract_features

# 13 kolom fitur biner yang dipakai model v2 (4 kolom terakhir di
# FEATURE_COLUMNS adalah kolom dataset, bukan fitur model).
MODEL_FEATURES = [
    "f_no_internet",
    "f_slow",
    "f_unstable",
    "f_device",
    "f_los",
    "f_cable_physical",
    "f_voice_issue",
    "f_device_old",
    "f_device_replace",
    "f_device_broken",
    "f_no_signal",
    "f_buffering",
    "f_power",
]


def extract_model_features(summary: str) -> dict[str, int]:
    """Ekstrak 13 fitur model dari teks keluhan (aturan Tahap 3 + 5)."""
    all_features = extract_features(summary)
    return {name: int(all_features[name]) for name in MODEL_FEATURES}


def detected_feature_names(features: dict[str, int]) -> list[str]:
    return [name for name, value in features.items() if value == 1]
