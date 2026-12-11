"""Data lookup pelanggan Cideng + roster teknisi.

Dua file JSON dimuat SEKALI saat startup (lifespan di main.py),
mirip model Random Forest. File-file ini HANYA dipakai untuk
verifikasi pelanggan dan penugasan teknisi — TIDAK PERNAH dipakai
sebagai fitur model (nomor internet, alamat, nama, dan NIK dilarang
jadi fitur; lihat Tahap 3).

- lookup_cideng.json: 4.809 pelanggan, kunci service_no 12 digit.
  Dibangun dari master data (docs/lookup-cideng.md). Data mentok
  8 Okt 2026; pelanggan baru setelah itu tidak ada di sini.
- technicians.json: 28 teknisi roster Oktober 2026, tanpa NIK.

Aturan yang dijaga di sini:
- Nama pelanggan "N" (placeholder) atau kosong -> None, supaya
  aplikasi tidak menampilkan "N" sebagai nama.
- nama_teknisi dari lookup adalah teknisi tiket TERAKHIR, bukan
  teknisi tetap. Pencocokan ke roster hanya lewat nama (dengan
  alias varian ejaan); nama yang tidak ada di roster -> None,
  JANGAN ditebak dari sektor lain.
- Sektor lookup "SEKTOR 1/2/3" -> angka 1/2/3; "B2B"/kosong -> None.
"""
import json
import re
from pathlib import Path

from app.core.config import PROJECT_ROOT

DATA_DIR = PROJECT_ROOT / "backend" / "app" / "data"
_SERVICE_NO_RE = re.compile(r"^\d{12}$")
_SEKTOR_RE = re.compile(r"(\d+)\s*$")


def normalize_service_no(raw: str) -> str | None:
    """Hapus spasi dan strip, lalu harus 12 digit angka.

    Mengembalikan nomor ternormalisasi, atau None kalau formatnya salah
    (mis. nomor telepon 9 digit, huruf, atau panjang bukan 12).
    """
    cleaned = re.sub(r"[\s\-]", "", raw or "")
    return cleaned if _SERVICE_NO_RE.match(cleaned) else None


def sector_number(sektor: str | None) -> int | None:
    """'SEKTOR 3' -> 3; 'B2B'/kosong -> None."""
    if not sektor:
        return None
    match = _SEKTOR_RE.search(sektor)
    return int(match.group(1)) if match else None


def display_name(name: str | None) -> str | None:
    """Nama 'N' (placeholder) atau kosong -> None."""
    if not name:
        return None
    stripped = str(name).strip()
    if not stripped or stripped.upper() == "N":
        return None
    return stripped


class DataStore:
    """Lookup pelanggan + roster teknisi, dimuat sekali saat startup."""

    def __init__(self) -> None:
        self.loaded = False
        self.customers: dict[str, dict] = {}
        self.technicians: list[dict] = []
        self._by_name: dict[str, dict] = {}
        self._aliases: dict[str, str] = {}

    def load(self) -> None:
        with open(DATA_DIR / "lookup_cideng.json", encoding="utf-8") as f:
            lookup = json.load(f)
        self.customers = lookup["customers"]
        with open(DATA_DIR / "technicians.json", encoding="utf-8") as f:
            roster = json.load(f)
        self.technicians = roster["technicians"]
        self._aliases = roster["meta"].get("aliases", {})
        self._by_name = {t["nama"]: t for t in self.technicians}
        self.loaded = True

    def match_technician(self, lookup_name: str | None) -> dict | None:
        """Cocokkan nama_teknisi lookup ke roster (dengan alias ejaan).

        Mengembalikan dict teknisi roster {nama, sektor, no_telp} atau
        None kalau nama tidak ada di roster — jangan ditebak.
        """
        if not lookup_name:
            return None
        name = re.sub(r"\s+", " ", str(lookup_name).strip().upper())
        name = self._aliases.get(name, name)
        return self._by_name.get(name)

    def technicians_by_sector(self, sector: int | None) -> list[dict]:
        if sector is None:
            return list(self.technicians)
        return [t for t in self.technicians if t["sektor"] == sector]


data_store = DataStore()
