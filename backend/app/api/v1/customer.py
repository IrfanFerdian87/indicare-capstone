"""INDICARE Backend API — lookup pelanggan Cideng dan roster teknisi.

Alur SOP: pelanggan memasukkan nomor internet (12 digit) di awal,
aplikasi memanggil GET /customer/{service_no} untuk verifikasi dan
mengambil alamat + sektor + teknisi terakhir dari master data.

Yang TIDAK dilakukan endpoint ini:
- Tidak memakai nomor internet/alamat/nama sebagai fitur model
  (Random Forest hanya membaca teks keluhan di /predict).
- Tidak mengarang teknisi: kalau nama_teknisi tidak ada di roster,
  field teknisi = null dan aplikasi menampilkan "Teknisi akan
  ditentukan oleh tim Cideng".
- Tidak menampilkan NIK (tidak ada di file data yang dimuat).
"""
from fastapi import APIRouter, HTTPException

from app.data.paket import dummy_paket_for
from app.data.store import data_store, display_name, normalize_service_no, sector_number
from app.ml.schemas import CustomerResponse, Technician

router = APIRouter()


@router.get("/customer/{service_no}", response_model=CustomerResponse)
def get_customer(service_no: str) -> CustomerResponse:
    normalized = normalize_service_no(service_no)
    if normalized is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Nomor internet harus 12 digit angka. "
                "Masukkan nomor internet 12 digit "
                "(contoh: 122510224324), bukan nomor telepon."
            ),
        )
    entry = data_store.customers.get(normalized)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Nomor tidak ditemukan di data Cideng. Periksa kembali "
                "12 digit nomor internet Anda, atau lanjutkan dengan "
                "alamat yang diketik manual."
            ),
        )
    matched = data_store.match_technician(entry.get("nama_teknisi"))
    return CustomerResponse(
        service_no=normalized,
        customer_name=display_name(entry.get("customer_name")),
        alamat=entry.get("alamat") or None,
        sektor=entry.get("sektor") or None,
        sektor_number=sector_number(entry.get("sektor")),
        nama_teknisi=entry.get("nama_teknisi") or None,
        teknisi=Technician(**matched) if matched else None,
        # SN ONT asli dari master data (baris terakhir pelanggan),
        # bukan simulasi. None kalau tidak tercatat di data.
        sn_ont=entry.get("sn_ont") or None,
        # Paket internet pelanggan — DATA DUMMY (SIMULASI), karena
        # master data tidak punya kolom paket/kecepatan.
        paket=dummy_paket_for(normalized),
    )


@router.get("/technicians", response_model=list[Technician])
def list_technicians(sector: int | None = None) -> list[Technician]:
    if sector is not None and sector not in (1, 2, 3):
        raise HTTPException(
            status_code=422,
            detail="Sektor harus 1, 2, atau 3.",
        )
    return [Technician(**t) for t in data_store.technicians_by_sector(sector)]
