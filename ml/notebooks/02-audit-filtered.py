"""Tahap 2 — second pass: usable subset after brief filters."""
import pandas as pd
PATH="/tmp/indicare-audit/master-clean.xlsx"
df=pd.read_excel(PATH, sheet_name="REKAP HARIAN NEW", engine="openpyxl")
print("total rows", len(df))
# base: INCIDENT not null
base=df[df["INCIDENT"].notna()].copy()
print("INCIDENT not null:", len(base))
rd=pd.to_datetime(base["REPORTED DATE"], errors="coerce")
print("REPORTED DATE parsed in base:", int(rd.notna().sum()), "year2026:", int((rd.dt.year==2026).sum()))
b2026=base[rd.dt.year==2026]
print("base + year 2026:", len(b2026))
print("SOURCE in b2026:\n", b2026["SOURCE TICKET"].value_counts(dropna=False))
cust=b2026[b2026["SOURCE TICKET"]=="CUSTOMER"]
print("CUSTOMER + 2026:", len(cust))
print("SERVICE TYPE in cust:\n", cust["SERVICE TYPE"].value_counts(dropna=False).head(15))
print("STATUS in cust:\n", cust["STATUS"].value_counts(dropna=False))
print("CLASSIFICATION FLAG in cust:\n", cust["CLASSIFICATION FLAG"].value_counts(dropna=False))
print("\nSYMPTOM top 30 in CUSTOMER 2026:")
print(cust["SYMPTOM"].value_counts(dropna=False).head(30))
print("\nCLASSIFICATION PATH top 20 in CUSTOMER 2026:")
print(cust["CLASSIFICATION PATH"].value_counts(dropna=False).head(20))
print("\nKENDALA AWAL top 20 in CUSTOMER 2026:")
print(cust["KENDALA AWAL"].value_counts(dropna=False).head(20))
# keyword mapping proposal on SYMPTOM text (lowercase)
s=cust["SYMPTOM"].fillna("").str.lower()
def cnt(pat):
    return int(s.str.contains(pat, regex=True).sum())
print("\nKeyword hits in SYMPTOM (CUSTOMER 2026):")
for name,pat in [
 ("mati total", r"mati total"),
 ("tidak bisa browsing / tidak bisa koneksi", r"tidak bisa browsing|tidak bisa koneksi"),
 ("lambat", r"lambat"),
 ("putus-putus / intermitten", r"putus|intermitten"),
 ("modem rusak / perangkat pelanggan / ont", r"modem rusak|perangkat pelanggan|ont"),
 ("kabel terjuntai / odp terbuka / fisik", r"kabel terjuntai|odp|odc terbuka|fisik"),
 ("proactive / predictive / maintenance", r"proactive|predictive|maintenance"),
 ("pergantian ont / permintaan / migrasi / cabut", r"pergantian ont|permintaan|migrasi|cabut"),
]:
    print(f"  {name}: {cnt(pat)}")
print("\nSUMMARY keyword hits in CUSTOMER 2026 (lowercase):")
sm=cust["SUMMARY"].fillna("").str.lower()
for name,pat in [("lambat",r"lambat"),("putus",r"putus"),("mati total",r"mati total"),("tidak bisa",r"tidak bisa"),("los",r"\blos\b"),("ont",r"ont")]:
    print(f"  {name}: {int(sm.str.contains(pat, regex=True).sum())}")
print("\nMissing in CUSTOMER 2026 for key cols:")
for c in ["SYMPTOM","SUMMARY","KENDALA AWAL","SERVICE TYPE","CUSTOMER SEGMENT","TECHNOLOGY","ONU RX","REDAMAN"]:
    print(f"  {c}: missing {int(cust[c].isna().sum())}/{len(cust)} = {cust[c].isna().mean()*100:.1f}%")
print("\nWITEL in CUSTOMER 2026:\n", cust["WITEL"].value_counts(dropna=False))
print("\nREPORTED DATE month CUSTOMER 2026:\n", pd.to_datetime(cust["REPORTED DATE"]).dt.month.value_counts().sort_index())
