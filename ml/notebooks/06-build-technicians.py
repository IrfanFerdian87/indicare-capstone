"""Bangun technicians.json dari roster DATA_NAKER_PT_API_2026_edit.xlsx.

Sumber: ~/workspace/user/files/DATA_NAKER_PT_API_2026_edit.xlsx,
sheet OKTOBER, 28 teknisi (Jabatan semuanya "Teknisi").

Aturan:
- Yang disimpan hanya {nama, sektor (angka 1/2/3), no_telp}.
  NIK TIDAK disimpan (tidak ditampilkan di aplikasi).
- Sektor roster "SEKTOR-JAKARTA PUSAT- CIDENG 1/2/3" -> angka 1/2/3,
  supaya cocok dengan sektor master data "SEKTOR 1/2/3".
- No Telp dinormalisasi ke digit saja, diawali 08: strip dihilangkan,
  awalan 62 diganti 0, nomor yang diawali 8 (mis. "856-9298-3010")
  ditambah 0 di depan. Semua 28 nomor lolos pola 08 + 10-13 digit
  setelah normalisasi (dicek di skrip, gagal -> error).
- Nama dinormalisasi: huruf besar, spasi ganda diciutkan, spasi
  di ujung dibuang.

Alias nama (varian ejaan orang yang sama, dari master data):
- AEP SAEPULLAH  -> AEP SAEFUL
- USUP SUPRIADI  -> USUP SUFRIADI
- AH.IRFANGI     -> AH IRFANGI
Alias ini dipakai backend saat mencocokkan nama_teknisi lookup
dengan roster. Nama lain yang tidak ada di roster (mis. ARI SYAMSURI,
MURAT, SEASON CITY) TIDAK dialias — tetap tidak cocok, supaya backend
tidak mengarang penugasan.

Jalankan dari root proyek indicare:
    ../../.venv/bin/python ml/notebooks/06-build-technicians.py
"""
import json
import re
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROSTER_PATH = Path.home() / "workspace" / "user" / "files" / "DATA_NAKER_PT_API_2026_edit.xlsx"
OUT_PATH = PROJECT_ROOT / "backend" / "app" / "data" / "technicians.json"

# Varian ejaan nama teknisi di master data -> nama di roster.
ALIASES = {
    "AEP SAEPULLAH": "AEP SAEFUL",
    "USUP SUPRIADI": "USUP SUFRIADI",
    "AH.IRFANGI": "AH IRFANGI",
}


def norm_name(value) -> str:
    return re.sub(r"\s+", " ", str(value).strip().upper())


def norm_phone(value) -> str:
    digits = re.sub(r"\D", "", str(value))
    if digits.startswith("62"):
        digits = "0" + digits[2:]
    elif digits.startswith("8"):
        digits = "0" + digits
    return digits


def main() -> None:
    df = pd.read_excel(ROSTER_PATH, sheet_name="OKTOBER", header=0)
    technicians = []
    for _, row in df.iterrows():
        sektor_text = str(row["Sektor"])
        match = re.search(r"(\d+)\s*$", sektor_text)
        if not match:
            raise ValueError(f"Sektor tidak bisa dibaca: {sektor_text!r}")
        phone = norm_phone(row["No Telp"])
        if not re.fullmatch(r"08\d{8,11}", phone):
            raise ValueError(f"No Telp tidak valid: {row['No Telp']!r} -> {phone!r}")
        technicians.append(
            {
                "nama": norm_name(row["Nama Karyawan"]),
                "sektor": int(match.group(1)),
                "no_telp": phone,
            }
        )

    technicians.sort(key=lambda t: (t["sektor"], t["nama"]))
    data = {
        "meta": {
            "source_file": "DATA_NAKER_PT_API_2026_edit.xlsx",
            "sheet": "OKTOBER",
            "total": len(technicians),
            "per_sector": {
                str(s): sum(1 for t in technicians if t["sektor"] == s)
                for s in (1, 2, 3)
            },
            "aliases": ALIASES,
            "note": (
                "Tanpa NIK. No Telp dinormalisasi ke format 08. "
                "Sektor angka 1/2/3, cocok dengan sektor master data."
            ),
        },
        "technicians": technicians,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Ditulis {OUT_PATH}: {len(technicians)} teknisi")
    print("Per sektor:", data["meta"]["per_sector"])


if __name__ == "__main__":
    main()
