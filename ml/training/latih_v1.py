"""INDICARE Tahap 4 — Training Random Forest (v1). [VERSI DEMO/BIMBINGAN]

Sama persis dengan ml/notebooks/04-train-random-forest.py, hanya jalurnya
disesuaikan supaya bisa jalan dari folder paket ini (tidak butuh file
master data). Dataset: data/indicare_v1_features.csv (2.265 baris,
7 fitur keyword + label, tanpa teks mentah).

Model utama: 7 fitur keyword biner saja.
Ablasi: (B) 5 fitur kuat saja (tanpa f_device, f_voice_issue),
        (C) 7 fitur tanpa class_weight (pembanding ketidakseimbangan).
Split: stratified 80:20, random_state=42. CV: stratified 5-fold (train).

Jalankan dari folder paket ini:
    python latih_v1.py

Hasil yang diharapkan (sama seperti laporan BAB IV Tabel 4.2-4.5):
    Model A: accuracy 0,5894 | macro F1 0,4817 | weighted F1 0,6835
    Model B: accuracy 0,5894 | macro F1 0,4779 | weighted F1 0,6828
    Model C: accuracy 0,8389 | macro F1 0,4517 | weighted F1 0,7980
    CV 5-fold macro F1 (train, Model A): 0,4761 +/- 0,0249
Waktu: sekitar 1-3 menit (tergantung laptop).
"""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "indicare_v1_features.csv"
OUT = ROOT / "model"
HASIL = ROOT / "hasil"

FEATURES_7 = ["f_no_internet", "f_slow", "f_unstable", "f_device",
              "f_los", "f_cable_physical", "f_voice_issue"]
FEATURES_5 = ["f_no_internet", "f_slow", "f_unstable", "f_los", "f_cable_physical"]
CLASSES = ["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"]

df = pd.read_csv(DATA)
print(f"rows: {len(df)}  cols: {list(df.columns)}")
print("label counts:\n", df["label"].value_counts().to_string())
print("label share (%):\n", (df["label"].value_counts(normalize=True) * 100).round(1).to_string())

X = df[FEATURES_7]
y = df["label"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y)
print(f"\ntrain: {len(X_train)}  test: {len(X_test)}")
print("train label counts:\n", y_train.value_counts().to_string())
print("test label counts:\n", y_test.value_counts().to_string())


def evaluate(name, features, class_weight):
    clf = RandomForestClassifier(
        n_estimators=300, class_weight=class_weight,
        random_state=42, n_jobs=-1)
    clf.fit(X_train[features], y_train)
    pred = clf.predict(X_test[features])
    acc = accuracy_score(y_test, pred)
    macro_f1 = f1_score(y_test, pred, average="macro", zero_division=0)
    weighted_f1 = f1_score(y_test, pred, average="weighted", zero_division=0)
    print(f"\n=== {name} ===")
    print(f"features: {features}  class_weight: {class_weight}")
    print(f"accuracy: {acc:.4f}  macro F1: {macro_f1:.4f}  weighted F1: {weighted_f1:.4f}")
    print(classification_report(y_test, pred, labels=CLASSES, target_names=CLASSES, zero_division=0))
    print("confusion matrix (rows=true, cols=pred, order NO_INTERNET, INTERNET_LAMBAT, KONEKSI_TIDAK_STABIL, GANGGUAN_PERANGKAT):")
    print(confusion_matrix(y_test, pred, labels=CLASSES))
    return clf, {"name": name, "features": features,
                 "class_weight": str(class_weight),
                 "accuracy": round(float(acc), 4),
                 "macro_f1": round(float(macro_f1), 4),
                 "weighted_f1": round(float(weighted_f1), 4),
                 "report": classification_report(
                     y_test, pred, labels=CLASSES, target_names=CLASSES,
                     zero_division=0, output_dict=True),
                 "confusion_matrix": confusion_matrix(y_test, pred, labels=CLASSES).tolist()}


results = []
clf_main, r_main = evaluate("A. Utama — 7 fitur, class_weight=balanced_subsample",
                            FEATURES_7, "balanced_subsample")
results.append(r_main)
_, r_b = evaluate("B. Ablasi — 5 fitur kuat, class_weight=balanced_subsample",
                  FEATURES_5, "balanced_subsample")
results.append(r_b)
_, r_c = evaluate("C. Pembanding — 7 fitur, tanpa class_weight",
                  FEATURES_7, None)
results.append(r_c)

# 5-fold stratified CV (macro F1) pada train, model utama
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_scores = cross_val_score(
    RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                           random_state=42, n_jobs=-1),
    X_train[FEATURES_7], y_train, cv=cv, scoring="f1_macro")
print(f"\nCV 5-fold macro F1 (train, model utama): mean={cv_scores.mean():.4f} "
      f"std={cv_scores.std():.4f}  folds={[round(float(s), 4) for s in cv_scores]}")

# Feature importances model utama
imp = sorted(zip(FEATURES_7, clf_main.feature_importances_),
             key=lambda t: -t[1])
print("\nFeature importances (model utama):")
for f, v in imp:
    print(f"  {f}: {v:.4f}")

# Simpan model utama + metadata (menimpa file model/ yang sudah ada —
# isinya sama, karena seed dan datanya sama)
OUT.mkdir(parents=True, exist_ok=True)
payload = {"model": clf_main, "features": FEATURES_7, "classes": CLASSES,
           "version": "random_forest_v1", "n_train": int(len(X_train)),
           "n_test": int(len(X_test)), "random_state": 42,
           "n_estimators": 300, "class_weight": "balanced_subsample"}
joblib.dump(payload, OUT / "random_forest_v1.pkl")
HASIL.mkdir(parents=True, exist_ok=True)
metrics = {"dataset_rows": int(len(df)), "train_rows": int(len(X_train)),
           "test_rows": int(len(X_test)), "test_size": 0.20, "random_state": 42,
           "cv_macro_f1_mean": round(float(cv_scores.mean()), 4),
           "cv_macro_f1_std": round(float(cv_scores.std()), 4),
           "cv_macro_f1_folds": [round(float(s), 4) for s in cv_scores],
           "feature_importances": {f: round(float(v), 4) for f, v in imp},
           "results": results}
(HASIL / "tahap4-metrics.json").write_text(json.dumps(metrics, indent=2))
print(f"\nSaved: {OUT / 'random_forest_v1.pkl'}")
print(f"Saved: {HASIL / 'tahap4-metrics.json'}")
print("\nSELESAI. Bandingkan angkanya dengan folder hasil-yang-diharapkan/tahap4-metrics.json")
