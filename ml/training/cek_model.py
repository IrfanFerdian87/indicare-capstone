"""INDICARE — Cek cepat model yang sudah jadi (TANPA training ulang).

Buat nunjukkin ke dosen kalau modelnya beneran ada dan jalan:
memuat model v1 dan v2 dari folder model/, lalu
  1. menilai keduanya di data uji yang sama (dari data/*.csv), dan
  2. menguji 9 keluhan natural dengan model v2.
Jalankan dari folder paket ini:
    python cek_model.py
Waktu: beberapa detik saja.

Hasil yang diharapkan:
    v1 test : accuracy 0,5894 | macro F1 0,4817 | weighted F1 0,6835
    v2 test : accuracy 0,6667 | macro F1 0,4892 | weighted F1 0,7134
    9 keluhan natural (v2): 7 dari 9 benar
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

from preprocessing import MODEL_FEATURES_V2, extract_features

ROOT = Path(__file__).resolve().parent
V1_FEATURES = [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue",
]
CLASSES = ["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"]

df = pd.read_csv(ROOT / "data" / "indicare_v2_features.csv")
y = df["label"]
_, Xte1, _, yte = train_test_split(
    df[V1_FEATURES], y, test_size=0.20, stratify=y, random_state=42)
_, Xte2, _, _ = train_test_split(
    df[MODEL_FEATURES_V2], y, test_size=0.20, stratify=y, random_state=42)
print(f"data uji: {len(yte)} baris (20% dari {len(df)}), split stratified random_state=42")

for nama, path, Xte in [
    ("v1", ROOT / "model" / "random_forest_v1.pkl", Xte1),
    ("v2", ROOT / "model" / "random_forest_v2.pkl", Xte2),
]:
    b = joblib.load(path)
    m = b["model"]
    pred = m.predict(Xte)
    print(f"\n=== model {nama} ({path.name}) ===")
    print(f"fitur: {b['features']}")
    print(f"accuracy: {accuracy_score(yte, pred):.4f}  "
          f"macro F1: {f1_score(yte, pred, average='macro'):.4f}  "
          f"weighted F1: {f1_score(yte, pred, average='weighted'):.4f}")
    print("confusion (rows=true, cols=pred):")
    print(confusion_matrix(yte, pred, labels=CLASSES))

print("\n=== 9 keluhan natural (model v2) ===")
b2 = joblib.load(ROOT / "model" / "random_forest_v2.pkl")
m2 = b2["model"]
tests = [
    "perangkat saya sudah usang apakah bisa diperbarui",
    "modem saya sudah usang, apakah bisa ada pembaruan",
    "wifi lemot banget buat nonton youtube",
    "internet mati total tidak bisa browsing",
    "internet putus nyambung terus",
    "lampu LOS di modem merah",
    "modem rusak tidak bisa nyala",
    "minta ganti modem baru",
    "internet lambat sudah lama",
]
for t in tests:
    f = extract_features(t)
    v = [f[n] for n in MODEL_FEATURES_V2]
    p = m2.predict_proba([v])[0]
    cls = list(m2.classes_)[int(p.argmax())]
    print(f"  [{cls} {max(p):.2f}] {t!r}")
print("\nYang benar: 7 dari 9 (yang salah: 'internet mati total' dan 'lampu LOS').")
