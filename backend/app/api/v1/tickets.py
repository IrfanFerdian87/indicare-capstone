"""INDICARE Backend API — tiket laporan (pelacakan progres).

Penyimpanan file JSON (app/data/tickets.json), BUKAN MySQL — itu
langkah terpisah nanti. Satu tiket dibuat aplikasi Flutter setelah
triase memutuskan gangguan masih ada dan teknisi ditampilkan.

- POST /tickets — buat tiket, status awal DITERIMA.
- GET /tickets/{ticket_id} — detail tiket + riwayat status.
- GET /tickets?service_no=... — daftar tiket satu pelanggan
  (untuk "Lacak Laporan").
- PATCH /tickets/{ticket_id}/status — pindah ke status berikutnya.
  Status wajib berurutan (DITERIMA -> DITUGASKAN -> DALAM_PERJALANAN
  -> TIBA_DI_LOKASI -> SELESAI -> TERKONFIRMASI); lompat status
  ditolak 422.
- PATCH /tickets/{ticket_id}/close — teknisi menutup tiket setelah
  selesai bekerja (hanya dari TIBA_DI_LOKASI -> SELESAI): mencatat
  gangguan aktual, penyebab dan tindakan (bahasa awam, dilihat
  pelanggan di riwayat), catatan internal (tidak dikembalikan ke
  pelanggan), dan siapa yang menutup. Penutupan HANYA untuk
  ditampilkan sebagai riwayat — BUKAN fitur model (aturan
  anti-sirkular Tahap 3). Riwayat perbaikan satu nomor dibaca lewat
  GET /tickets?service_no=... (tiket yang punya `penutupan`).
- PATCH /tickets/{ticket_id}/confirm — konfirmasi pelanggan
  setelah SELESAI: {"teratasi": true} -> TERKONFIRMASI (final);
  {"teratasi": false} -> kembali ke DALAM_PERJALANAN + pesan
  otomatis di chat tiket. Hanya dari SELESAI, kalau belum 422.
- POST /tickets/{ticket_id}/photos — unggah foto dokumentasi
  perangkat (multipart: jenis "sn_lama"/"sn_baru", file gambar,
  sn_tertulis opsional). GET daftarnya di
  /tickets/{ticket_id}/photos; file disajikan di
  /tickets/{ticket_id}/photos/{nama_file}. File disimpan lokal di
  server (backend/app/data/photos/), bukan cloud.
- POST /tickets/{ticket_id}/messages — kirim pesan chat di dalam
  aplikasi (pengirim "pelanggan" atau "teknisi"). GET daftarnya di
  /tickets/{ticket_id}/messages. Chat ini menggantikan WhatsApp —
  nomor HP teknisi dan pelanggan tidak dipertukarkan (privasi).
  Tidak ada WebSocket — aplikasi memakai polling.

Tidak ada NIK atau data sensitif lain di tiket.
"""
import mimetypes

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.data.store import data_store, display_name, normalize_service_no
from app.data.tickets_store import STATUS_FLOW, ticket_store
from app.ml.schemas import (
    Technician,
    TicketCloseRequest,
    TicketConfirmRequest,
    TicketCreateRequest,
    TicketMessage,
    TicketMessageCreateRequest,
    TicketPenutupan,
    TicketPhoto,
    TicketResponse,
    TicketStatusUpdateRequest,
)

router = APIRouter()


def _to_response(ticket: dict) -> TicketResponse:
    tech = ticket.get("teknisi")
    raw_close = ticket.get("penutupan")
    # Penutupan versi pelanggan: HANYA field publik. `catatan_teknisi`
    # tidak pernah dikirim ke aplikasi pelanggan (internal teknisi —
    # dashboard web membacanya langsung dari store).
    penutupan = None
    if raw_close:
        penutupan = TicketPenutupan(
            gangguan_aktual=raw_close["gangguan_aktual"],
            penyebab=raw_close["penyebab"],
            tindakan=raw_close["tindakan"],
            ditutup_oleh=raw_close.get("ditutup_oleh"),
            waktu_selesai=raw_close["waktu_selesai"],
        )
    return TicketResponse(
        ticket_id=ticket["ticket_id"],
        service_no=ticket["service_no"],
        customer_name=ticket.get("customer_name"),
        alamat=ticket["alamat"],
        sektor=ticket.get("sektor"),
        kelas=ticket["kelas"],
        confidence=ticket.get("confidence"),
        teknisi=Technician(**tech) if tech else None,
        status=ticket["status"],
        riwayat=ticket["riwayat"],
        dibuat_pada=ticket["dibuat_pada"],
        penutupan=penutupan,
    )


@router.post("/tickets", response_model=TicketResponse, status_code=201)
def create_ticket(request: TicketCreateRequest) -> TicketResponse:
    normalized = normalize_service_no(request.service_no)
    if normalized is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Nomor internet harus 12 digit angka. "
                "Masukkan nomor internet 12 digit "
                "(contoh: 122510224324), bukan nomor telepon."
            ),
        )
    teknisi = None
    if request.teknisi_nama:
        matched = data_store.match_technician(request.teknisi_nama)
        if matched is not None:
            teknisi = matched
        elif request.teknisi_no_telp:
            teknisi = {
                "nama": request.teknisi_nama.strip(),
                "sektor": request.sektor_number or 0,
                "no_telp": request.teknisi_no_telp,
            }
        else:
            # Nama teknisi tidak ada di roster dan tidak ada nomor
            # teleponnya: jangan mengarang, simpan tanpa teknisi.
            teknisi = None
    ticket = ticket_store.create(
        {
            "service_no": normalized,
            "customer_name": display_name(request.customer_name),
            "alamat": request.alamat,
            "sektor": request.sektor_number,
            "kelas": request.kelas,
            "confidence": request.confidence,
            "teknisi": teknisi,
        }
    )
    return _to_response(ticket)


@router.get("/tickets", response_model=list[TicketResponse])
def list_tickets(service_no: str | None = None) -> list[TicketResponse]:
    if service_no is None:
        return [_to_response(t) for t in ticket_store.list_by_service_no("")]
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
    return [
        _to_response(t) for t in ticket_store.list_by_service_no(normalized)
    ]


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: str) -> TicketResponse:
    ticket = ticket_store.get(ticket_id.strip().upper())
    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    return _to_response(ticket)


@router.patch("/tickets/{ticket_id}/status", response_model=TicketResponse)
def update_ticket_status(
    ticket_id: str, request: TicketStatusUpdateRequest
) -> TicketResponse:
    new_status = (request.status or "").strip().upper()
    if new_status not in STATUS_FLOW:
        raise HTTPException(
            status_code=422,
            detail=(
                "Status harus salah satu dari: " + ", ".join(STATUS_FLOW) + "."
            ),
        )
    ticket, error = ticket_store.advance(ticket_id.strip().upper(), new_status)
    if error == "not_found":
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    if error == "skip_not_allowed":
        current = ticket_store.get(ticket_id.strip().upper())
        current_status = current["status"] if current else "-"
        raise HTTPException(
            status_code=422,
            detail=(
                "Status tidak boleh lompat. Status saat ini "
                f"{current_status}; status berikutnya yang diizinkan "
                "adalah satu langkah setelahnya."
            ),
        )
    return _to_response(ticket)  # type: ignore[arg-type]


@router.patch("/tickets/{ticket_id}/close", response_model=TicketResponse)
def close_ticket(
    ticket_id: str, request: TicketCloseRequest
) -> TicketResponse:
    """Teknisi menutup tiket setelah selesai bekerja di lapangan.

    Hanya boleh saat status TIBA_DI_LOKASI (status tetap berurutan);
    status pindah ke SELESAI dan penutupan tercatat: gangguan aktual
    yang ditemukan teknisi, penyebab dan tindakan dalam bahasa awam
    (yang dilihat pelanggan di riwayat), catatan internal (tidak
    dikembalikan ke pelanggan), dan siapa yang menutup. Pelanggan
    lalu mengonfirmasi lewat /confirm seperti biasa.

    Penutupan HANYA untuk ditampilkan sebagai riwayat — BUKAN fitur
    model (aturan anti-sirkular Tahap 3).
    """
    tid = ticket_id.strip().upper()
    ticket, error = ticket_store.close(
        tid,
        request.gangguan_aktual,
        request.penyebab,
        request.tindakan,
        request.catatan_teknisi,
        request.ditutup_oleh,
    )
    if error == "not_found":
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    if error == "not_tiba":
        current = ticket_store.get(tid)
        current_status = current["status"] if current else "-"
        raise HTTPException(
            status_code=422,
            detail=(
                "Tiket hanya bisa ditutup saat status Tiba di Lokasi. "
                f"Status saat ini {current_status}."
            ),
        )
    if error == "invalid_gangguan":
        raise HTTPException(
            status_code=422,
            detail="Gangguan aktual tidak dikenal.",
        )
    if error == "empty_field":
        raise HTTPException(
            status_code=422,
            detail=(
                "Penyebab, tindakan, dan nama teknisi yang menutup "
                "tidak boleh kosong."
            ),
        )
    if error == "too_long":
        raise HTTPException(
            status_code=422,
            detail="Ada teks penutupan yang melewati batas panjang.",
        )
    return _to_response(ticket)  # type: ignore[arg-type]


@router.patch("/tickets/{ticket_id}/confirm", response_model=TicketResponse)
def confirm_ticket(
    ticket_id: str, request: TicketConfirmRequest
) -> TicketResponse:
    """Konfirmasi pelanggan setelah status SELESAI.

    {"teratasi": true}  -> TERKONFIRMASI (status final, tiket tertutup).
    {"teratasi": false} -> kembali ke DALAM_PERJALANAN + pesan otomatis
    di chat tiket, supaya teknisi menindaklanjuti.
    Hanya boleh saat status SELESAI; kalau belum, ditolak 422.
    """
    tid = ticket_id.strip().upper()
    ticket, error = ticket_store.confirm(tid, request.teratasi)
    if error == "not_found":
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    if error == "not_selesai":
        current = ticket_store.get(tid)
        current_status = current["status"] if current else "-"
        raise HTTPException(
            status_code=422,
            detail=(
                "Konfirmasi hanya bisa dilakukan saat status Selesai. "
                f"Status saat ini {current_status}."
            ),
        )
    return _to_response(ticket)  # type: ignore[arg-type]


def _photo_response(ticket_id: str, photo: dict) -> TicketPhoto:
    return TicketPhoto(
        jenis=photo["jenis"],
        nama_file=photo["nama_file"],
        sn_tertulis=photo.get("sn_tertulis"),
        waktu=photo["waktu"],
        url=f"/tickets/{ticket_id}/photos/{photo['nama_file']}",
    )


@router.post(
    "/tickets/{ticket_id}/photos",
    response_model=TicketPhoto,
    status_code=201,
)
async def upload_ticket_photo(
    ticket_id: str,
    jenis: str = Form(...),
    sn_tertulis: str | None = Form(None),
    file: UploadFile = File(...),
) -> TicketPhoto:
    """Unggah foto dokumentasi perangkat (penggantian modem).

    Multipart: jenis "sn_lama" (SN ONT sebelum diganti) atau "sn_baru"
    (SN ONT sesudah diganti), file gambar (maks 5 MB), sn_tertulis
    opsional (nomor SN yang diketik, supaya SN lama vs baru bisa
    dibandingkan). File disimpan lokal di server, bukan cloud.
    """
    tid = ticket_id.strip().upper()
    content = await file.read()
    photo, error = ticket_store.save_photo(
        tid,
        (jenis or "").strip().lower(),
        sn_tertulis,
        content,
        file.filename or "foto",
        file.content_type,
    )
    if error == "not_found":
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    if error == "bad_jenis":
        raise HTTPException(
            status_code=422,
            detail='Jenis foto harus "sn_lama" atau "sn_baru".',
        )
    if error == "not_image":
        raise HTTPException(
            status_code=422,
            detail="File harus berupa gambar (JPG/PNG).",
        )
    if error == "too_large":
        raise HTTPException(
            status_code=422,
            detail="Ukuran foto maksimal 5 MB.",
        )
    return _photo_response(tid, photo)  # type: ignore[arg-type]


@router.get(
    "/tickets/{ticket_id}/photos", response_model=list[TicketPhoto]
)
def list_ticket_photos(ticket_id: str) -> list[TicketPhoto]:
    """Daftar metadata foto dokumentasi perangkat pada satu tiket."""
    tid = ticket_id.strip().upper()
    photos = ticket_store.get_photos(tid)
    if photos is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    return [_photo_response(tid, p) for p in photos]


@router.get("/tickets/{ticket_id}/photos/{nama_file}")
def get_ticket_photo(ticket_id: str, nama_file: str):
    """Sajikan satu file foto dokumentasi perangkat."""
    tid = ticket_id.strip().upper()
    path = ticket_store.photo_path(tid, nama_file)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail="Foto tidak ditemukan.",
        )
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type)


@router.post(
    "/tickets/{ticket_id}/messages",
    response_model=TicketMessage,
    status_code=201,
)
def send_ticket_message(
    ticket_id: str, request: TicketMessageCreateRequest
) -> TicketMessage:
    tid = ticket_id.strip().upper()
    if ticket_store.get(tid) is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    message = ticket_store.add_message(tid, request.pengirim, request.teks)
    return TicketMessage(**message)  # type: ignore[arg-type]


@router.get(
    "/tickets/{ticket_id}/messages", response_model=list[TicketMessage]
)
def list_ticket_messages(ticket_id: str) -> list[TicketMessage]:
    tid = ticket_id.strip().upper()
    messages = ticket_store.get_messages(tid)
    if messages is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Laporan tidak ditemukan. Periksa kembali nomor tiket "
                "Anda (contoh: IND-20261210-0001)."
            ),
        )
    return [TicketMessage(**m) for m in messages]
