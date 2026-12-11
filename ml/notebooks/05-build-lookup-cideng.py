"""Build tabel lookup pelanggan Cideng untuk aplikasi Flutter INDICARE.

Sumber : ~/workspace/user/files/MASTER_DATA_0_sh3m.xlsx
         sheet "REKAP HARIAN NEW" (dibaca lewat salinan bersih di /tmp,
         karena file asli gagal dibaca openpyxl akibat bug autoFilter —
         cara yang sama seperti audit Tahap 2; file asli TIDAK diubah).
Output: ~/workspace/indicare/backend/app/data/lookup_cideng.json

Aturan (sesuai penugasan):
- Kolom kunci: SERVICE NO (bukan 'SERVICE NO;' — itu hanya SERVICE NO
  + akhiran ';', kolom turunan hasil export).
- Hanya nomor internet 12 digit (contoh 122510224324). Nilai SERVICE NO
  lain (nomor telepon 9 digit, 10 digit, 'NN') tidak masuk lookup.
- Per nomor: ambil baris TERAKHIR (REPORTED DATE paling baru; seri
  diselesaikan dengan urutan baris di file).
- Hanya nomor Cideng: baris terakhir yang WORKZONE-nya workzone lain
  (KMY/GBI/KDY/JAG/TBE/CKG/CWA) dikeluarkan; WORKZONE kosong tetap
  dipakai karena alamat/sektor/teknisinya jelas Cideng.
- Field output: service_no, customer_name, alamat, sektor,
  nama_teknisi, sn_ont (SN ONT dari baris terakhir; data ASLI dari
  master data — bukan simulasi, bukan karangan). TIDAK ada NIK,
  CONTACT PHONE/EMAIL, CUSTOMER ID, SERVICE ID, CLID.
- ODP: master data TIDAK punya kolom ODP (TERITORY NEAR/FAR END
  hampir kosong; IMPACTED SITE hanya "Jumlah Site:1"). Jadi ODP
  tidak pernah masuk lookup — aplikasi menulis "tidak tercatat
  di data", jangan mengarang nama ODP.
- Pembersihan minimal: strip spasi; string kosong -> null; nilai
  harfiah 'SEKTOR' pada kolom SEKTOR -> null (bukan nama sektor,
  melainkan header kolom yang terketik sebagai nilai).
- Nama pelanggan 'N' (66 entri) dibiarkan apa adanya — diduga placeholder
  tapi tidak bisa dipastikan, jadi tidak dihapus/diganti.
"""

import json
from pathlib import Path

import pandas as pd

SRC = "/tmp/indicare-lookup/master-clean.xlsx"
SHEET = "REKAP HARIAN NEW"
OUT = Path("/home/hatch/workspace/indicare/backend/app/data/lookup_cideng.json")

NON_CID_WORKZONES = {"KMY", "GBI", "KDY", "JAG", "TBE", "CKG", "CWA", "REG-2"}


def clean(v):
    """Strip string; kosong/NaN -> None."""
    if pd.isna(v):
        return None
    s = str(v).strip()
    return s if s else None


def main() -> None:
    cols = ["REPORTED DATE", "WORKZONE", "CUSTOMER NAME",
            "SERVICE NO", "SEKTOR", "NAMA TEKNISI", "ALAMAT", "SN ONT"]
    df = pd.read_excel(SRC, sheet_name=SHEET, usecols=cols)
    print("baris terbaca:", len(df))

    df["sn"] = df["SERVICE NO"].map(
        lambda v: None if pd.isna(v) else str(v).strip())
    d12 = df[df["sn"].str.fullmatch(r"\d{12}", na=False)].copy()
    print("baris SERVICE NO 12 digit:", len(d12),
          "| unik:", d12["sn"].nunique())

    # Baris terakhir per nomor: REPORTED DATE terbaru, seri = urutan file.
    d12["_ord"] = range(len(d12))
    d12s = d12.sort_values(["REPORTED DATE", "_ord"], na_position="last")
    latest = d12s.groupby("sn", as_index=False).tail(1).set_index("sn")
    print("nomor unik 12 digit:", len(latest))

    # Keluarkan nomor yang baris terakhirnya workzone non-Cideng.
    excluded = latest[latest["WORKZONE"].notna()
                      & ~latest["WORKZONE"].isin(["CID"])]
    print("dikeluarkan (workzone non-CID):", len(excluded),
          sorted(excluded["WORKZONE"].unique().tolist()))
    final = latest[latest["WORKZONE"].isna()
                   | (latest["WORKZONE"] == "CID")].copy()
    print("entri lookup final:", len(final))

    customers = {}
    for sn, r in final.sort_index().iterrows():
        sektor = clean(r["SEKTOR"])
        if sektor == "SEKTOR":  # nilai harfiah, bukan nama sektor
            sektor = None
        customers[str(sn)] = {
            "customer_name": clean(r["CUSTOMER NAME"]),
            "alamat": clean(r["ALAMAT"]),
            "sektor": sektor,
            "nama_teknisi": clean(r["NAMA TEKNISI"]),
            "sn_ont": clean(r["SN ONT"]),
        }

    n = len(customers)
    cov = {
        f: round(sum(1 for c in customers.values() if c[f]) / n * 100, 1)
        for f in ["customer_name", "alamat", "sektor", "nama_teknisi",
                  "sn_ont"]
    }
    print("coverage %:", cov)

    payload = {
        "meta": {
            "source_file": "MASTER_DATA_0_sh3m.xlsx",
            "sheet": SHEET,
            "key_column": "SERVICE NO (12 digit)",
            "total_entries": n,
            "coverage_pct": cov,
            "excluded_non_cideng": len(excluded),
            "excluded_non_12digit_unique_values": 789,
            "rule": "baris terakhir per nomor (REPORTED DATE terbaru)",
            "note": "6 field, tanpa data sensitif. "
                    "WORKZONE kosong tetap dipakai (alamat/sektor/teknisi Cideng). "
                    "Nilai SEKTOR harfiah 'SEKTOR' dinormalisasi ke null. "
                    "sn_ont adalah SN ONT asli dari master data (bukan "
                    "simulasi); ODP tidak ada di master data, jadi tidak "
                    "pernah diisi — aplikasi menulis 'tidak tercatat di data'.",
        },
        "customers": customers,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("ditulis:", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
