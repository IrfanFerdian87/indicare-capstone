"""INDICARE Tahap 2 — Audit dataset MASTER DATA 2026.
Reads only aggregated counts. Does NOT print PII values.
"""
import pandas as pd, numpy as np, re
from collections import Counter

PATH = "/tmp/indicare-audit/master-clean.xlsx"  # cleaned copy: autoFilter stripped, calcChain removed; values unchanged vs original MASTER_DATA_0_sh3m.xlsx
SHEET = "REKAP HARIAN NEW"

df = pd.read_excel(PATH, sheet_name=SHEET, engine="openpyxl")
print(f"ROWS={len(df)} COLS={len(df.columns)}")
print("COLUMNS:")
for i, c in enumerate(df.columns):
    print(f"  {i}: {c!r} dtype={df[c].dtype} missing={int(df[c].isna().sum())} missing_pct={df[c].isna().mean()*100:.1f}% nunique={df[c].nunique(dropna=True)}")

# REPORTED DATE
print("\n--- REPORTED DATE ---")
rd = pd.to_datetime(df["REPORTED DATE"], errors="coerce")
print("parsed_ok:", int(rd.notna().sum()), "parse_fail:", int(rd.isna().sum()))
print("min:", rd.min(), "max:", rd.max())
print("by year:\n", rd.dt.year.value_counts(dropna=False).sort_index())
print("by month 2026:\n", rd[rd.dt.year==2026].dt.month.value_counts().sort_index())
print("other years sample count:", int(((rd.dt.year.notna()) & (rd.dt.year!=2026)).sum()))

for col in ["INCIDENT","STATUS","OWNER GROUP","CUSTOMER SEGMENT","SERVICE TYPE","WITEL","CHANNEL","SOURCE TICKET","CLASSIFICATION FLAG","INCIDENT DOMAIN","SYMPTOM","CLASSIFICATION PATH","TEMPLATE TICKET","KENDALA AWAL"]:
    if col in df.columns:
        print(f"\n--- {col} top 20 ---")
        vc = df[col].astype(str).value_counts(dropna=False).head(20)
        for k,v in vc.items():
            print(f"  {k!r}: {v}")
        print(f"  nunique={df[col].nunique(dropna=True)} missing={int(df[col].isna().sum())}")

print("\n--- DUPLICATES ---")
print("dup full rows:", int(df.duplicated().sum()))
for col in ["INCIDENT","TICKET ID GAMAS","SERVICE NO","CUSTOMER ID"]:
    if col in df.columns:
        s=df[col].dropna()
        print(f"dup {col}: rows={len(s)} unique={s.nunique()} dup_extra={len(s)-s.nunique()}")

print("\n--- SUMMARY sample (first 10 non-null, truncated 120 chars) ---")
for v in df["SUMMARY"].dropna().head(10):
    print(" ", str(v)[:120])

print("\n--- SYMPTOM vs SUMMARY cross-check (top SYMPTOM) ---")
print(df["SYMPTOM"].value_counts(dropna=False).head(30))
