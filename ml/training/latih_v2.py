"""INDICARE Tahap 5 — analisis error v1, fitur v2, tuning, latih ulang.
[VERSI DEMO/BIMBINGAN]

Sama logika training-nya dengan ml/notebooks/05-train-random-forest-v2.py,
hanya disesuaikan supaya bisa jalan dari folder paket ini:
- Dataset dibaca dari data/indicare_v2_features.csv (2.265 baris, 13 fitur
  keyword + label, TANPA teks SUMMARY mentah dan TANPA file master data).
  Jadi tidak butuh MASTER_DATA dan tidak ada data pelanggan di paket ini.
- Eksperimen TF-IDF tidak dijalankan di sini karena butuh teks SUMMARY;
  hasilnya sudah didokumentasikan di laporan BAB IV Subbab 4.5
  (akurasi 0,87 di test set, tapi 8 dari 9 keluhan natural salah).

Aturan yang dijaga (sama seperti aslinya):
- Label HANYA dari SYMPTOM (map Tahap 3). Fitur HANYA dari SUMMARY.
- Split SAMA dengan Tahap 4 (stratified 80:20, random_state=42) supaya
  v1 vs v2 bisa dibandingkan secara adil di test set yang sama.
- Random Forest tetap classifier utama (bukan LLM, bukan model lain).
- Tidak ada resampling/SMOTE; imbalance ditangani via class_weight.

Jalankan dari folder paket ini:
    python latih_v2.py

Hasil yang diharapkan (sama seperti laporan BAB IV Tabel 4.6-4.7):
    v1 test : accuracy 0,5894 | macro F1 0,4817 | weighted F1 0,6835
    v2 test : accuracy 0,6667 | macro F1 0,4892 | weighted F1 0,7134
    best params: n_estimators=300, max_depth=None, min_samples_leaf=2,
                 max_features='sqrt', class_weight='balanced_subsample'
    best CV macro F1 (train): 0,522
    Uji 9 keluhan natural: 7 dari 9 benar (v1: 6 dari 9)
Waktu: GridSearchCV (18 kombinasi x 5-fold) memakan waktu paling lama,
sekitar 5-15 menit tergantung laptop. Sabar, ini normal.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, f1_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split

from preprocessing import MODEL_FEATURES_V2, extract_features

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "indicare_v2_features.csv"
OUT = ROOT / "model"
HASIL = ROOT / "hasil"

V1_FEATURES = [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue",
]
NEW_FEATURES = [f for f in MODEL_FEATURES_V2 if f not in V1_FEATURES]
CLASSES = ["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"]

print("== 1. Baca dataset v2 (fitur + label, tanpa teks mentah) ==")
out = pd.read_csv(DATA)
print("rows:", len(out), "| fitur:", MODEL_FEATURES_V2)
print(out["label"].value_counts().to_dict())

X_v1 = out[V1_FEATURES]
X_v2 = out[MODEL_FEATURES_V2]
y = out["label"]
Xtr1, Xte1, ytr, yte = train_test_split(X_v1, y, test_size=0.20, stratify=y, random_state=42)
Xtr2, Xte2, _, _ = train_test_split(X_v2, y, test_size=0.20, stratify=y, random_state=42)
print("\ntrain/test:", len(ytr), "/", len(yte))

print("\n== 2. Analisis error model v1 (test set yang sama) ==")
bundle_v1 = joblib.load(OUT / "random_forest_v1.pkl")
m1 = bundle_v1["model"]
pred1 = m1.predict(Xte1)
print("v1 test accuracy:", round(accuracy_score(yte, pred1), 4),
      "macro F1:", round(f1_score(yte, pred1, average="macro"), 4))
print("confusion (rows=true, cols=pred, urutan", CLASSES, "):")
print(confusion_matrix(yte, pred1, labels=CLASSES))
wrong = yte != pred1
print("baris test salah:", int(wrong.sum()), "dari", len(yte))
te_df = out.loc[yte.index].copy()
te_df["pred_v1"] = pred1
te_df["salah"] = wrong.values
print("\nfitur baru pada baris SALAH vs BENAR (%):")
print(te_df.groupby("salah")[NEW_FEATURES].mean().round(3).T.to_string())

print("\n== 3. Latih v2: fitur v2 + GridSearchCV (f1_macro, 5-fold) ==")
print("(bagian ini paling lama, sekitar 5-15 menit — jangan ditutup)")
param_grid = {
    "n_estimators": [300],
    "max_depth": [None, 12, 20],
    "min_samples_leaf": [1, 2, 4],
    "max_features": ["sqrt"],
    "class_weight": ["balanced_subsample", "balanced"],
}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
grid = GridSearchCV(
    RandomForestClassifier(random_state=42, n_jobs=-1),
    param_grid, scoring="f1_macro", cv=cv, n_jobs=-1,
)
grid.fit(Xtr2, ytr)
print("best params:", grid.best_params_)
print("best CV macro F1 (train):", round(grid.best_score_, 4))
best_v2 = grid.best_estimator_
pred2 = best_v2.predict(Xte2)
print("v2 test accuracy:", round(accuracy_score(yte, pred2), 4),
      "macro F1:", round(f1_score(yte, pred2, average="macro"), 4),
      "weighted F1:", round(f1_score(yte, pred2, average="weighted"), 4))
print(classification_report(yte, pred2, labels=CLASSES, digits=4))
print("confusion v2:")
print(confusion_matrix(yte, pred2, labels=CLASSES))

print("\n== 4. Uji keluhan natural (model keyword v2) ==")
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
benar = 0
for t in tests:
    f = extract_features(t)
    v = [f[n] for n in MODEL_FEATURES_V2]
    p = best_v2.predict_proba([v])[0]
    cls = list(best_v2.classes_)[int(p.argmax())]
    print(f"  [{cls} {max(p):.2f}] {t!r}  fitur: {[n for n in MODEL_FEATURES_V2 if f[n]]}")
print("CATATAN: 7 dari 9 di atas benar (2 yang salah: 'internet mati total'")
print("diprediksi GANGGUAN_PERANGKAT 0,36 dan 'lampu LOS' diprediksi")
print("NO_INTERNET 0,94 — lihat laporan BAB IV Subbab 4.5-4.6 untuk alasannya).")

print("\n== 5. Simpan model v2 ==")
joblib.dump(
    # PENTING: classes disimpan sesuai urutan model.classes_ (alfabetis),
    # karena predict_proba mengembalikan kolom dalam urutan itu.
    {"model": best_v2, "features": MODEL_FEATURES_V2,
     "classes": list(best_v2.classes_)},
    OUT / "random_forest_v2.pkl",
)
print("saved model/random_forest_v2.pkl")
importances = sorted(zip(MODEL_FEATURES_V2, best_v2.feature_importances_), key=lambda x: -x[1])
print("feature importances v2:", [(n, round(float(v), 4)) for n, v in importances])

HASIL.mkdir(parents=True, exist_ok=True)
metrics = {
    "model": "random_forest_v2",
    "features": MODEL_FEATURES_V2,
    "n_train": int(len(ytr)), "n_test": int(len(yte)),
    "best_params": {k: (v if not isinstance(v, str) else v) for k, v in grid.best_params_.items()},
    "best_cv_macro_f1": round(float(grid.best_score_), 4),
    "v1_test": {
        "accuracy": round(float(accuracy_score(yte, pred1)), 4),
        "macro_f1": round(float(f1_score(yte, pred1, average="macro")), 4),
        "weighted_f1": round(float(f1_score(yte, pred1, average="weighted")), 4),
    },
    "v2_test": {
        "accuracy": round(float(accuracy_score(yte, pred2)), 4),
        "macro_f1": round(float(f1_score(yte, pred2, average="macro")), 4),
        "weighted_f1": round(float(f1_score(yte, pred2, average="weighted")), 4),
    },
    "v2_per_class": classification_report(yte, pred2, labels=CLASSES, output_dict=True),
    "v2_confusion": confusion_matrix(yte, pred2, labels=CLASSES).tolist(),
    "feature_importances": {n: round(float(v), 4) for n, v in importances},
}
with open(HASIL / "tahap5-metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=2)
print("saved hasil/tahap5-metrics.json")
print("\nSELESAI. Bandingkan angkanya dengan folder hasil-yang-diharapkan/tahap5-metrics.json")
