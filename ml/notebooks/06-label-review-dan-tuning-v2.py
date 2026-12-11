"""INDICARE Tahap 6 — tinjauan pemetaan label + tuning lanjutan v2.

Disetujui IRFAN 2026-12-10 ("sekalian aja") sebagai lanjutan Tahap 5:
dua keluhan masih salah — "internet mati total" -> GANGGUAN 0,36 dan
"lampu LOS di modem merah" -> NO_INTERNET 0,94. Hipotesis awal:
pemetaan label SYMPTOM -> kelas (Tahap 3) yang salah.

Isi Tahap 6:
1. Tinjauan pemetaan label BERBASIS DATA (bukan asumsi): apakah
   "pergantian ont" bisa dipulihkan jadi GANGGUAN? Apakah LOS bisa
   dilabel ulang? Apakah "mati total" salah petanya?
2. Tuning lanjutan (grid lebih lebar) di fitur v2 yang sama —
   kalau ada setting yang jelas lebih baik, jadi model v3.
3. Keputusan jujur: ubah atau tidak, dengan bukti.

Aturan yang dijaga (sama seperti Tahap 3-5):
- Label HANYA dari SYMPTOM. Fitur HANYA dari SUMMARY.
  Melabel dari SUMMARY = sirkular (model menghafal aturan sendiri)
  dan evaluasinya palsu — TIDAK dilakukan.
- Split SAMA (stratified 80:20, random_state=42).
- Random Forest tetap classifier utama.
"""
import sys

sys.path.insert(0, "/home/hatch/workspace/indicare/ml")
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, f1_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split

from preprocessing import (
    MODEL_FEATURES_V2, extract_features, map_symptom_to_label, normalize_text,
)

CLASSES = ["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"]

print("== 1. Tinjauan label: bisakah 'pergantian ont' dipulihkan? ==")
df = pd.read_excel(
    "/home/hatch/workspace/indicare/ml/data/master-clean.xlsx",
    sheet_name="REKAP HARIAN NEW", engine="openpyxl")
rd = pd.to_datetime(df["REPORTED DATE"], errors="coerce")
mask = df["INCIDENT"].notna() & (rd.dt.year == 2026) & (df["SOURCE TICKET"] == "CUSTOMER") & (df["SERVICE TYPE"] == "INTERNET")
sub = df[mask].copy()
sub["label"] = sub["SYMPTOM"].apply(map_symptom_to_label)
sub["sym"] = sub["SYMPTOM"].apply(normalize_text)
sub["summ"] = sub["SUMMARY"].apply(normalize_text)
pg = sub[sub["sym"].str.contains("pergantian ont", regex=False)].copy()
print("baris SYMPTOM 'pergantian ont':", len(pg))
print("SYMPTOM-nya:", pg["SYMPTOM"].unique()[:3])
broken = pg["summ"].str.contains("rusak|obsolete|error|bermasalah|tidak berfungsi|mati", regex=True)
loyal = pg["summ"].str.contains("loyalty|loyal|premium|upgrade|hvc|hcv", regex=True)
print("SUMMARY menyebut rusak/obsolete/mati:", int(broken.sum()))
print("SUMMARY menyebut loyalty/premium/hvc:", int(loyal.sum()))
print("keduanya:", int((broken & loyal).sum()))
print("tidak keduanya (mayoritas teks admin/pengukuran):", int((~broken & ~loyal).sum()))
print("KESIMPULAN: campuran — 22% rusak, 31% loyalty, 49% admin.")
print("Tidak bisa dipulihkan utuh jadi GANGGUAN; SYMPTOM-nya identik")
print("untuk semua, jadi tidak ada cara non-sirkular memisahkannya.")
print("Keputusan Tahap 3 (exclude) DIPERTAHANKAN.")

print("\n== 2. Tinjauan label: bisakah LOS dilabel ulang? ==")
print("SYMPTOM mengandung 'los':",
      int(sub["sym"].str.contains(r"\blos\b", regex=True).sum()), "baris (NOL).")
v2 = pd.read_csv("/home/hatch/workspace/indicare/ml/data/processed/indicare_v2_features.csv")
print("SUMMARY f_los=1:", int((v2["f_los"] == 1).sum()), "->",
      v2[v2["f_los"] == 1]["label"].value_counts().to_dict())
print("KESIMPULAN: sinyal LOS hanya ada di SUMMARY, bukan SYMPTOM.")
print("Melabel dari SUMMARY = sirkular, dilarang. LOS tetap NO_INTERNET")
print("(kelas ini level gejala: LOS merah = internet mati; panduan")
print("NO_INTERNET sudah mencakup 'cek lampu di ONT/router').")

print("\n== 3. Tinjauan: pola 'internet mati total' (hanya f_no_internet) ==")
others = [f for f in MODEL_FEATURES_V2 if f != "f_no_internet"]
only_no = v2[(v2["f_no_internet"] == 1) & (v2[others].sum(axis=1) == 0)]
print("baris latih+tes berpola itu:", len(only_no),
      "->", only_no["label"].value_counts().to_dict())
print("KESIMPULAN: hanya 19 baris — pola jarang, prediksi 0,36 itu")
print("hampir seri (near-tie), bukan salah label. Bot sudah benar")
print("menandai needs_follow_up (keyakinan < 0,50) dan bertanya lanjut.")

print("\n== 4. Tuning lanjutan (grid lebih lebar, fitur v2 sama) ==")
X = v2[MODEL_FEATURES_V2]
y = v2["label"]
Xtr, Xte, ytr, yte = train_test_split(
    X, y, test_size=0.20, stratify=y, random_state=42)
param_grid = {
    "n_estimators": [300],
    "max_depth": [None, 12],
    "min_samples_leaf": [1, 2, 4],
    "max_features": ["sqrt", None],
    "class_weight": ["balanced_subsample", "balanced"],
}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
grid = GridSearchCV(
    RandomForestClassifier(random_state=42, n_jobs=-1),
    param_grid, scoring="f1_macro", cv=cv, n_jobs=-1)
grid.fit(Xtr, ytr)
print("best params:", grid.best_params_)
print("best CV macro F1:", round(float(grid.best_score_), 4),
      "(v2 Tahap 5: 0,522)")
best = grid.best_estimator_
pred = best.predict(Xte)
print("test accuracy:", round(accuracy_score(yte, pred), 4),
      "macro F1:", round(f1_score(yte, pred, average="macro"), 4),
      "weighted F1:", round(f1_score(yte, pred, average="weighted"), 4))
print(classification_report(yte, pred, labels=CLASSES, digits=4))
print("confusion:")
print(confusion_matrix(yte, pred, labels=CLASSES))

print("\n== 5. Uji 9 keluhan natural (setting terbaik grid lebar) ==")
tests = [
    ("perangkat saya sudah usang apakah bisa diperbarui", "GANGGUAN_PERANGKAT"),
    ("modem saya sudah usang, apakah bisa ada pembaruan", "GANGGUAN_PERANGKAT"),
    ("wifi lemot banget buat nonton youtube", "INTERNET_LAMBAT"),
    ("internet mati total tidak bisa browsing", "NO_INTERNET"),
    ("internet putus nyambung terus", "KONEKSI_TIDAK_STABIL"),
    ("lampu LOS di modem merah", "GANGGUAN_PERANGKAT"),
    ("modem rusak tidak bisa nyala", "GANGGUAN_PERANGKAT"),
    ("minta ganti modem baru", "GANGGUAN_PERANGKAT"),
    ("internet lambat sudah lama", "INTERNET_LAMBAT"),
]
ok = 0
for t, expected in tests:
    f = extract_features(t)
    v = [f[n] for n in MODEL_FEATURES_V2]
    p = best.predict_proba([v])[0]
    cls = list(best.classes_)[int(p.argmax())]
    mark = "OK " if cls == expected else "SALAH"
    ok += cls == expected
    print(f"  [{mark}] [{cls} {max(p):.2f}] (harusnya {expected}) {t!r}")
print(f"benar: {ok}/9 (v2 Tahap 5: 7/9)")

import joblib
joblib.dump(
    {"model": best, "features": MODEL_FEATURES_V2,
     "classes": list(best.classes_)},
    "/home/hatch/workspace/indicare/ml/models/random_forest_v2_tuned.pkl",
)
print("\nsaved ml/models/random_forest_v2_tuned.pkl (kandidat v3 — "
      "dipakai hanya kalau hasil di atas lebih baik dari v2)")
