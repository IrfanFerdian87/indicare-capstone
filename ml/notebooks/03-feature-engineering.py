"""Tahap 3 runner: build processed v1 dataset from MASTER DATA (cleaned copy)."""
import sys
sys.path.insert(0, "/home/hatch/workspace/indicare/ml")
import pandas as pd
from preprocessing import map_symptom_to_label, extract_features, normalize_flag, normalize_category, FEATURE_COLUMNS

PATH = "/tmp/indicare-audit/master-clean.xlsx"
df = pd.read_excel(PATH, sheet_name="REKAP HARIAN NEW", engine="openpyxl")
print("total rows", len(df))
rd = pd.to_datetime(df["REPORTED DATE"], errors="coerce")
mask = df["INCIDENT"].notna() & (rd.dt.year == 2026) & (df["SOURCE TICKET"] == "CUSTOMER") & (df["SERVICE TYPE"] == "INTERNET")
sub = df[mask].copy()
print("filtered CUSTOMER 2026 INTERNET:", len(sub))
sub["label"] = sub["SYMPTOM"].apply(map_symptom_to_label)
print(sub["label"].value_counts(dropna=False))
# Save UNMAPPED symptom counts (aggregated only, no PII rows)
unmapped = sub[sub["label"] == "UNMAPPED_REVIEW"]["SYMPTOM"].value_counts()
unmapped.to_csv("/home/hatch/workspace/indicare/docs/unmapped-symptom-counts.csv", header=["count"])
print("unmapped distinct symptoms:", len(unmapped))
usable = sub[sub["label"].isin(["NO_INTERNET", "INTERNET_LAMBAT", "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"])].copy()
print("usable 4-class:", len(usable))
print(usable["label"].value_counts())
# Features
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
# Normalize categorical values: strip/upper, collapse rare? Keep as-is for Tahap 3, report counts.
print("\ncustomer_segment:\n", out["customer_segment"].value_counts(dropna=False).head(10))
print("\ntechnology:\n", out["technology"].value_counts(dropna=False).head(10))
print("\nclassification_flag:\n", out["classification_flag"].value_counts(dropna=False))
print("\nreported_month:\n", out["reported_month"].value_counts().sort_index())
print("\nfeature means by label:")
print(out.groupby("label")[["f_no_internet","f_slow","f_unstable","f_device","f_los","f_cable_physical","f_voice_issue"]].mean().round(3))
print("\nfeature overall means:")
print(out[["f_no_internet","f_slow","f_unstable","f_device","f_los","f_cable_physical","f_voice_issue"]].mean().round(3))
print("\nrows with all text features = 0:", int((out[["f_no_internet","f_slow","f_unstable","f_device","f_los","f_cable_physical","f_voice_issue"]].sum(axis=1)==0).sum()))
out.to_csv("/home/hatch/workspace/indicare/ml/data/processed/indicare_v1_features.csv", index=False)
print("saved ml/data/processed/indicare_v1_features.csv rows:", len(out), "cols:", list(out.columns))
