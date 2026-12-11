"""INDICARE Tahap 5 — analisis error v1, fitur v2, tuning, latih ulang.

Disetujui IRFAN 2026-12-10 ("iya latih sampe pandai modelnya").
Aturan yang dijaga:
- Label HANYA dari SYMPTOM (map Tahap 3). Fitur HANYA dari SUMMARY.
- Split SAMA dengan Tahap 4 (stratified 80:20, random_state=42) supaya
  v1 vs v2 bisa dibandingkan secara adil di test set yang sama.
- Random Forest tetap classifier utama (bukan LLM, bukan model lain).
- Tidak ada resampling/SMOTE; imbalance ditangani via class_weight
  (dicoba 'balanced_subsample' vs 'balanced' di grid).
- TF-IDF hanya sebagai eksperimen pembanding (Model D), tetap RF.

Keluaran:
- ml/data/processed/indicare_v2_features.csv (2.265 baris, 13 fitur)
- ml/models/random_forest_v2.pkl (bundle: model + features + classes)
- docs/tahap5-output.txt, docs/tahap5-metrics.json
"""
import json
import sys

sys.path.insert(0, "/home/hatch/workspace/indicare/ml")
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, f1_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split

from preprocessing import (
    MODEL_FEATURES_V2, extract_features, map_symptom_to_label,
    normalize_category, normalize_flag, normalize_text,
)

V1_FEATURES = [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue",
]
NEW_FEATURES = [f for f in MODEL_FEATURES_V2 if f not in V1_FEATURES]
CLASSES = ["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"]
PATH = "/home/hatch/workspace/indicare/ml/data/master-clean.xlsx"

print("== 1. Rebuild dataset (filter sama seperti Tahap 3) ==")
df = pd.read_excel(PATH, sheet_name="REKAP HARIAN NEW", engine="openpyxl")
rd = pd.to_datetime(df["REPORTED DATE"], errors="coerce")
mask = df["INCIDENT"].notna() & (rd.dt.year == 2026) & (df["SOURCE TICKET"] == "CUSTOMER") & (df["SERVICE TYPE"] == "INTERNET")
sub = df[mask].copy()
sub["label"] = sub["SYMPTOM"].apply(map_symptom_to_label)
usable = sub[sub["label"].isin(CLASSES)].copy()
print("usable 4-class:", len(usable))
print(usable["label"].value_counts().to_dict())

feats = usable["SUMMARY"].apply(extract_features)
feat_df = pd.DataFrame(list(feats))
out = pd.DataFrame({
    "incident_id": usable["INCIDENT"].values,
    "reported_month": pd.to_datetime(usable["REPORTED DATE"]).dt.month.values,
    "customer_segment": usable["CUSTOMER SEGMENT"].apply(normalize_category).values,
    "technology": usable["TECHNOLOGY"].apply(normalize_category).values,
    "classification_flag": usable["CLASSIFICATION FLAG"].apply(normalize_flag).values,
    "label": usable["label"].values,
})
out = pd.concat([out, feat_df.reset_index(drop=True)], axis=1)
out["summary_norm"] = usable["SUMMARY"].apply(normalize_text).values
out.to_csv("/home/hatch/workspace/indicare/ml/data/processed/indicare_v2_features.csv", index=False)
print("saved v2 features csv:", len(out), "rows")

print("\n== 2. Cakupan fitur baru (per label, %) ==")
rates = out.groupby("label")[NEW_FEATURES].mean().round(3) * 100
print(rates.to_string())
print("\ncounts overall:")
print(out[NEW_FEATURES].sum().to_dict())
print("rows with all 13 text features = 0:",
      int((out[MODEL_FEATURES_V2].sum(axis=1) == 0).sum()), "(v1 dulu: 267)")

X_v1 = out[V1_FEATURES]
X_v2 = out[MODEL_FEATURES_V2]
y = out["label"]
Xtr1, Xte1, ytr, yte = train_test_split(X_v1, y, test_size=0.20, stratify=y, random_state=42)
Xtr2, Xte2, _, _ = train_test_split(X_v2, y, test_size=0.20, stratify=y, random_state=42)
print("\ntrain/test:", len(ytr), "/", len(yte))

print("\n== 3. Analisis error model v1 (test set yang sama) ==")
bundle_v1 = joblib.load("/home/hatch/workspace/indicare/ml/models/random_forest_v1.pkl")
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
print("\ncontoh SUMMARY baris salah (maks 8, tanpa PII — hanya teks keluhan):")
for s in te_df[te_df["salah"]]["summary_norm"].head(8):
    print(" -", s[:120])

print("\n== 4. Latih v2: fitur v2 + GridSearchCV (f1_macro, 5-fold) ==")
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

print("\n== 5. Pembanding Model D: TF-IDF (1-2 gram, 800 fitur) + RF ==")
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
vec = TfidfVectorizer(max_features=800, ngram_range=(1, 2), sublinear_tf=True)
Xtr_t = vec.fit_transform(out.loc[ytr.index, "summary_norm"])
Xte_t = vec.transform(out.loc[yte.index, "summary_norm"])
m_tfidf = RandomForestClassifier(
    n_estimators=300, class_weight="balanced_subsample", random_state=42, n_jobs=-1)
m_tfidf.fit(Xtr_t, ytr)
pred_t = m_tfidf.predict(Xte_t)
print("TF-IDF+RF test accuracy:", round(accuracy_score(yte, pred_t), 4),
      "macro F1:", round(f1_score(yte, pred_t, average="macro"), 4),
      "weighted F1:", round(f1_score(yte, pred_t, average="weighted"), 4))
print(classification_report(yte, pred_t, labels=CLASSES, digits=4))
joblib.dump(
    {"model": m_tfidf, "vectorizer": vec, "features": "tfidf-800",
     "classes": list(m_tfidf.classes_)},
    "/home/hatch/workspace/indicare/ml/models/random_forest_v2_tfidf.pkl",
)
print("saved ml/models/random_forest_v2_tfidf.pkl (model + vectorizer)")
print("\nTF-IDF+RF pada keluhan nyata (label dipetakan via model.classes_):")
for t in tests:
    v = vec.transform([normalize_text(t)])
    p = m_tfidf.predict_proba(v)[0]
    cls = list(m_tfidf.classes_)[int(p.argmax())]
    print(f"  [{cls} {max(p):.2f}] {t!r}")
print("CATATAN: TF-IDF terlihat bagus di test set (akurasi 0,87) tapi")
print("keluhan natural di atas kebanyakan salah — train/serve skew:")
print("SUMMARY historis berisi teks tiket sistem (kode, 'tbc', 'inet'),")
print("bukan keluhan natural pelanggan. Jadi TF-IDF TIDAK dipakai")
print("sebagai model produksi; model keyword v2 yang dipakai.")

print("\n== 6. Uji keluhan nyata (model keyword v2) ==")
for t in tests:
    f = extract_features(t)
    v = [f[n] for n in MODEL_FEATURES_V2]
    p = best_v2.predict_proba([v])[0]
    cls = list(best_v2.classes_)[int(p.argmax())]
    print(f"  [{cls} {max(p):.2f}] {t!r}  fitur: {[n for n in MODEL_FEATURES_V2 if f[n]]}")

print("\n== 7. Simpan model v2 ==")
joblib.dump(
    # PENTING: classes disimpan sesuai urutan model.classes_ (alfabetis),
    # karena predict_proba mengembalikan kolom dalam urutan itu. Bundle
    # v1 menyimpan classes dalam urutan [NO_INTERNET, ...] sehingga
    # backend salah memasangkan probabilitas NO_INTERNET <-> GANGGUAN.
    # Lihat docs/TAHAP-5-training-ulang.md bagian "Bug label tertukar".
    {"model": best_v2, "features": MODEL_FEATURES_V2,
     "classes": list(best_v2.classes_)},
    "/home/hatch/workspace/indicare/ml/models/random_forest_v2.pkl",
)
print("saved ml/models/random_forest_v2.pkl")
importances = sorted(zip(MODEL_FEATURES_V2, best_v2.feature_importances_), key=lambda x: -x[1])
print("feature importances v2:", [(n, round(float(v), 4)) for n, v in importances])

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
    "tfidf_rf_test": {
        "accuracy": round(float(accuracy_score(yte, pred_t)), 4),
        "macro_f1": round(float(f1_score(yte, pred_t, average="macro")), 4),
        "weighted_f1": round(float(f1_score(yte, pred_t, average="weighted")), 4),
    },
    "v2_per_class": classification_report(yte, pred2, labels=CLASSES, output_dict=True),
    "v2_confusion": confusion_matrix(yte, pred2, labels=CLASSES).tolist(),
    "feature_importances": {n: round(float(v), 4) for n, v in importances},
}
with open("/home/hatch/workspace/indicare/docs/tahap5-metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=2)
print("saved docs/tahap5-metrics.json")
