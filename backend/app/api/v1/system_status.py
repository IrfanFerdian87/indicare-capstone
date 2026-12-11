"""INDICARE Backend API — status sistem (SIMULASI) + dashboard dummy.

GET /system-status/{service_no} mengembalikan status sistem
SIMULASI untuk satu nomor internet — nilai contoh deterministik
dari hash nomornya (app/data/simulation.py), BUKAN pengukuran
jaringan nyata. Kalau nomor tidak ada di lookup, tetap
dikembalikan status simulasi generik (jangan error).

GET /dummy-dashboard adalah halaman web dummy yang menampilkan
data yang sama untuk beberapa nomor contoh, supaya dosen bisa
membuka web-nya dan melihat "sistem" yang dibaca aplikasi.

Aturan yang dijaga:
- Tidak ada akses ke sistem jaringan asli (larangan perusahaan;
  akses asli butuh VPN GlobalProtect yang harus aktif terus).
- Nilai dummy TIDAK PERNAH dipakai sebagai fitur model.
- Tidak ada NIK di response mana pun.
"""
from fastapi import APIRouter, HTTPException

from app.data.paket import dummy_paket_for
from app.data.simulation import simulate_system_status
from app.data.store import data_store, normalize_service_no
from app.ml.schemas import SystemStatusResponse

router = APIRouter()


@router.get("/system-status/{service_no}", response_model=SystemStatusResponse)
def system_status(service_no: str) -> SystemStatusResponse:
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
    found = normalized in data_store.customers
    entry = data_store.customers.get(normalized, {})
    # SN ONT adalah data ASLI dari master data (baris terakhir
    # pelanggan), BUKAN nilai simulasi — jadi ditambahkan terpisah
    # dari simulate_system_status() dan aplikasi menampilkannya
    # dengan label "dari data master".
    return SystemStatusResponse(
        **simulate_system_status(normalized, pelanggan_ditemukan=found),
        sn_ont=entry.get("sn_ont") or None,
        # Paket internet pelanggan — DATA DUMMY (SIMULASI), karena
        # master data tidak punya kolom paket/kecepatan.
        paket=dummy_paket_for(normalized),
    )
