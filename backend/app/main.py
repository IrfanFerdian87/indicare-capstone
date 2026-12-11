"""INDICARE Backend API — FastAPI app.

Jalankan dari folder backend/:
    cd backend
    ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

Model Random Forest v1 dimuat SEKALI saat startup (lifespan) dan
disimpan di memori. Endpoint yang tersedia:
- GET  /health   — status server + info model
- POST /predict  — klasifikasi keluhan (JSON {"summary": "..."})
- GET  /customer/{service_no} — lookup pelanggan Cideng
- GET  /technicians[?sector=1|2|3] — roster teknisi per sektor
- GET  /system-status/{service_no} — status sistem (SIMULASI,
  data dummy — bukan pengukuran jaringan nyata)
- GET  /dummy-dashboard — halaman web dummy monitoring (SIMULASI)
- POST /tickets — buat tiket laporan (status awal DITERIMA)
- GET  /tickets/{ticket_id} — detail tiket + riwayat status
- GET  /tickets?service_no=... — daftar tiket satu pelanggan
- PATCH /tickets/{ticket_id}/status — pindah ke status berikutnya
  (harus berurutan, tidak boleh lompat)
- PATCH /tickets/{ticket_id}/confirm — konfirmasi pelanggan
  setelah SELESAI ({"teratasi": true} -> TERKONFIRMASI final;
  false -> kembali ke DALAM_PERJALANAN + pesan otomatis di chat)
- POST /tickets/{ticket_id}/messages — kirim pesan chat di dalam
  aplikasi (pengirim "pelanggan" atau "teknisi", pengganti WhatsApp)
- GET  /tickets/{ticket_id}/messages — daftar pesan chat tiket
- POST /tickets/{ticket_id}/photos — unggah foto dokumentasi
  perangkat (multipart: jenis "sn_lama"/"sn_baru", file gambar)
- GET  /tickets/{ticket_id}/photos — daftar foto tiket
- GET  /tickets/{ticket_id}/photos/{nama_file} — sajikan file foto
- GET  /docs     — dokumentasi OpenAPI otomatis (Swagger UI)

Yang BELUM ada di tahap ini (jangan dikira sudah jadi):
- MySQL, autentikasi, dan Conversation Manager.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import (
    customer,
    dummy_dashboard,
    health,
    predict,
    system_status,
    tickets,
)
from app.data.store import data_store
from app.data.tickets_store import ticket_store
from app.ml.model_loader import model_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_store.load()
    data_store.load()
    ticket_store.load()
    yield


app = FastAPI(
    title="INDICARE Backend API",
    description=(
        "Klasifikasi awal gangguan IndiHome dengan Random Forest v1. "
        "Hasil prediksi adalah klasifikasi awal, bukan diagnosis final."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(customer.router)
app.include_router(system_status.router)
app.include_router(dummy_dashboard.router)
app.include_router(tickets.router)


@app.get("/")
def root() -> dict:
    return {
        "service": "INDICARE Backend API",
        "model_version": "random_forest_v1",
        "model_loaded": model_store.loaded,
        "data_loaded": data_store.loaded,
        "endpoints": [
            "GET /health",
            "POST /predict",
            "GET /customer/{service_no}",
            "GET /technicians",
            "GET /system-status/{service_no}",
            "GET /dummy-dashboard",
            "POST /tickets",
            "GET /tickets/{ticket_id}",
            "GET /tickets?service_no=...",
            "PATCH /tickets/{ticket_id}/status",
            "PATCH /tickets/{ticket_id}/confirm",
            "POST /tickets/{ticket_id}/messages",
            "GET /tickets/{ticket_id}/messages",
            "POST /tickets/{ticket_id}/photos",
            "GET /tickets/{ticket_id}/photos",
            "GET /docs",
        ],
    }
