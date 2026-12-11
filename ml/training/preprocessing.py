"""INDICARE Tahap 3 — Feature engineering & preprocessing (v1).

Aturan yang dipakai (disetujui Tahap 2, user bilang "oke" 2026-12-02):
- v1 dibatasi SERVICE TYPE = INTERNET saja.
- Label dari pemetaan SYMPTOM (lihat map_symptom_to_label).
- UNMAPPED dibuang untuk v1 (daftar agregatnya disimpan, bukan baris PII).
- Penanganan imbalance: stratified split, metrik per kelas (Tahap 4-5).
  Tidak ada resampling di Tahap 3.

Anti-leakage yang dijaga di sini:
- Label HANYA dari SYMPTOM.
- Fitur teks HANYA dari SUMMARY (teks keluhan), BUKAN dari SYMPTOM.
  Kalau fitur juga diambil dari SYMPTOM, model hanya menghafal aturan
  pemetaan label — sirkular dan nilai evaluasinya palsu.
- Kolom leakage (CAUSE, RESOLUTION, SOLUTION, TSC/SCC RESULT, ONU RX,
  REDAMAN, PERBAIKAN, WORKLOG, RESOLVE DATE, STATUS) tidak pernah dibaca
  sebagai fitur. Kolom PII tidak pernah dibaca sebagai fitur.
- Fitur chatbot yang tidak ada di data historis (jumlah perangkat,
  aktivitas saat gangguan, cakupan perangkat) TIDAK dibuat-buat di sini.
"""
import re

LABEL_MAP_PRIORITY = [
    ("NO_INTERNET", [r"mati total", r"tidak bisa koneksi"]),
    ("INTERNET_LAMBAT", [r"lambat"]),
    ("KONEKSI_TIDAK_STABIL", [r"intermitten", r"putus-putus"]),
    ("GANGGUAN_PERANGKAT", [r"modem rusak", r"perangkat pelanggan", r"ap mati"]),
]
EXCLUDE_PATTERNS = [r"pergantian ont", r"permintaan", r"migrasi", r"cabut", r"project"]


def normalize_text(s: str) -> str:
    if s is None or (isinstance(s, float) and s != s):
        return ""
    t = str(s).lower()
    t = re.sub(r"null\s*\|\s*", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def map_symptom_to_label(symptom: str) -> str:
    """Return label, 'LAINNYA_EXCLUDE', or 'UNMAPPED_REVIEW'."""
    t = normalize_text(symptom)
    if not t:
        return "UNMAPPED_REVIEW"
    for label, patterns in LABEL_MAP_PRIORITY:
        if any(re.search(p, t) for p in patterns):
            return label
    if any(re.search(p, t) for p in EXCLUDE_PATTERNS):
        return "LAINNYA_EXCLUDE"
    return "UNMAPPED_REVIEW"


def normalize_flag(s: str) -> str:
    t = normalize_text(s)
    if not t:
        return "UNKNOWN"
    t = t.replace("non technical", "NON_TECHNICAL").replace("nontechnical", "NON_TECHNICAL")
    return t.upper().replace(" ", "_")


def normalize_category(s: str) -> str:
    """Upper-case + strip, so Fiber/FIBER and Copper/COPPER merge."""
    t = normalize_text(s)
    if not t:
        return "UNKNOWN"
    return t.upper().replace(" ", "_")


def extract_features(summary: str) -> dict:
    """Keyword flags from SUMMARY only (customer complaint text).

    v1 (Tahap 3): 7 fitur. v2 (Tahap 5, disetujui IRFAN 2026-12-10):
    +6 fitur dari kata kunci yang ditemukan di analisis error v1 —
    semuanya tetap dari SUMMARY saja, bukan dari SYMPTOM (anti-sirkular
    tetap dijaga) dan bukan dari data teknisi / penyebab final / PII.
    - f_device_old: perangkat/modem usang atau sudah lama dipakai.
    - f_device_replace: minta ganti / perbarui perangkat.
    - f_device_broken: perangkat rusak / error / bermasalah.
    - f_no_signal: tidak ada sinyal sama sekali.
    - f_buffering: buffering saat streaming (lambat).
    - f_power: masalah listrik / PLN (internet ikut mati).
    """
    t = normalize_text(summary)
    def has(pat):
        return int(bool(re.search(pat, t)))
    return {
        "f_no_internet": has(r"mati total|tidak bisa|tidak ada internet|no internet|mati\b"),
        "f_slow": has(r"lambat|lemot|loading"),
        "f_unstable": has(r"putus|intermitten|kadang"),
        "f_device": has(r"modem|ont|router|stb|perangkat"),
        "f_los": has(r"\blos\b"),
        "f_cable_physical": has(r"kabel|odp|odc|fisik"),
        "f_voice_issue": has(r"telepon|nada|voice"),
        "f_device_old": has(r"usang|jadul|lawas|\blama\b|\btua\b|obsolete"),
        "f_device_replace": has(r"ganti|perbarui|pembaruan|penggantian|pergantian|upgrade|tukar"),
        "f_device_broken": has(r"rusak|error|bermasalah|tidak berfungsi|tidak bisa dipakai"),
        "f_no_signal": has(r"tidak ada sinyal|sinyal hilang|no signal|sinyal lemah"),
        "f_buffering": has(r"buffering|\bbuffer\b"),
        "f_power": has(r"listrik|\bpln\b|mati lampu"),
    }


FEATURE_COLUMNS = [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue",
    "f_device_old", "f_device_replace", "f_device_broken",
    "f_no_signal", "f_buffering", "f_power",
    "customer_segment", "technology", "classification_flag", "reported_month",
]
MODEL_FEATURES_V2 = [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue",
    "f_device_old", "f_device_replace", "f_device_broken",
    "f_no_signal", "f_buffering", "f_power",
]
LABEL_COLUMN = "label"
