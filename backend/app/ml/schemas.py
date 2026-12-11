"""INDICARE Backend API — skema request/response (Pydantic v2)."""
from typing import Literal

from pydantic import BaseModel, field_validator


class PaketInfo(BaseModel):
    """Paket internet pelanggan — DATA DUMMY (SIMULASI).

    Master data tidak punya kolom paket/kecepatan (KODE PRODUK hanya
    terisi 1 dari 20.650 baris), jadi paket diturunkan deterministik
    dari nomor internet (lihat app/data/paket.py). maks_perangkat
    adalah perkiraan praktis, bukan spesifikasi resmi dan bukan
    batas keras. Aplikasi wajib menampilkan label SIMULASI.
    """

    nama: str
    kecepatan_mbps: int
    maks_perangkat: int
    cocok_untuk: str
    sumber: str = "SIMULASI"


class PredictRequest(BaseModel):
    summary: str
    # Nomor internet pelanggan (opsional, 12 digit). Kalau diisi,
    # /predict menyertakan info paket (dummy) dan — untuk kelas
    # INTERNET_LAMBAT — satu langkah panduan yang menjelaskan paket
    # tersebut. Tidak dipakai sebagai fitur model.
    service_no: str | None = None

    @field_validator("summary")
    @classmethod
    def summary_must_not_be_blank(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("summary tidak boleh kosong")
        return value.strip()


class Guidance(BaseModel):
    title: str
    steps: list[str]
    note: str


class PredictResponse(BaseModel):
    predicted_class: str
    probabilities: dict[str, float]
    confidence: float
    features: dict[str, int]
    detected_features: list[str]
    guidance: Guidance
    # Kalimat pembuka percakapan (3 varian per kelas, dipilih
    # deterministik dari teks keluhan — lihat response_generator.py).
    # Hanya pembingkaian; isi panduan tetap di field guidance.
    pembuka: str
    needs_follow_up: bool
    follow_up_question: str | None = None
    model_version: str
    disclaimer: str
    # Info paket (dummy) pelanggan, kalau service_no diisi di request.
    paket: PaketInfo | None = None


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_version: str
    n_features: int
    features: list[str]
    classes: list[str]


class Technician(BaseModel):
    """Satu teknisi roster (tanpa NIK — tidak ditampilkan di aplikasi)."""

    nama: str
    sektor: int
    no_telp: str


class CustomerResponse(BaseModel):
    """Hasil lookup pelanggan Cideng berdasarkan nomor internet.

    customer_name None kalau nama di data "N" atau kosong (tampilkan
    alamat sebagai identitas). nama_teknisi adalah teknisi dari tiket
    TERAKHIR pelanggan, bukan teknisi tetap; teknisi adalah hasil
    pencocokan nama itu ke roster (dengan no_telp) atau None kalau
    tidak ada di roster — aplikasi tidak boleh mengarang penggantinya.
    """

    service_no: str
    customer_name: str | None
    alamat: str | None
    sektor: str | None
    sektor_number: int | None
    nama_teknisi: str | None
    teknisi: Technician | None
    # SN ONT asli dari master data (baris terakhir pelanggan) — data
    # nyata, BUKAN simulasi. None kalau tidak tercatat di data.
    sn_ont: str | None = None
    # Paket internet pelanggan — DATA DUMMY (SIMULASI), lihat PaketInfo.
    paket: PaketInfo


class SystemStatusResponse(BaseModel):
    """Hasil pemeriksaan sistem — DATA DUMMY (SIMULASI).

    Bukan pengukuran jaringan nyata: nilai diturunkan secara
    deterministik dari nomor internet (lihat app/data/simulation.py).
    odp_terdekat selalu null karena dataset tidak punya data ODP.
    simulated_at adalah stempel waktu saat endpoint dipanggil.

    Pengecualian: `sn_ont` adalah data ASLI dari master data (SN ONT
    dari baris terakhir pelanggan), bukan nilai simulasi — jadi
    aplikasi wajib menampilkannya dengan label "dari data master",
    terpisah dari badge SIMULASI.
    """

    service_no: str
    label: str
    status_jalur: str
    odp_terdekat: str | None
    redaman_dbm: float
    sinkronisasi_terakhir: str
    sinkronisasi_menit_lalu: int
    simulated_at: str
    pelanggan_ditemukan: bool
    catatan: str
    sn_ont: str | None = None
    # Paket internet pelanggan — DATA DUMMY (SIMULASI), lihat PaketInfo.
    paket: PaketInfo | None = None


# ---------------------------------------------------------------------------
# Tiket laporan (pelacakan progres). Penyimpanan file JSON, bukan MySQL.
# Status harus berurutan: DITERIMA -> DITUGASKAN -> DALAM_PERJALANAN
# -> TIBA_DI_LOKASI -> SELESAI -> TERKONFIRMASI. Status terakhir
# (TERKONFIRMASI) hanya lewat konfirmasi pelanggan setelah SELESAI;
# kalau pelanggan menjawab belum teratasi, status kembali ke
# DALAM_PERJALANAN + pesan otomatis di chat. Tanpa NIK, tanpa data
# sensitif lain.
# ---------------------------------------------------------------------------

#: Empat kelas gangguan model Random Forest v1.
MODEL_CLASSES = (
    "NO_INTERNET",
    "INTERNET_LAMBAT",
    "KONEKSI_TIDAK_STABIL",
    "GANGGUAN_PERANGKAT",
)


class TicketCreateRequest(BaseModel):
    """Body POST /tickets. teknisi_nama boleh kosong (teknisi belum
    ditentukan tim Cideng); customer_name dan sektor_number opsional
    (diisi dari lookup pelanggan bila ada)."""

    service_no: str
    customer_name: str | None = None
    alamat: str
    kelas: str
    confidence: float | None = None
    teknisi_nama: str | None = None
    teknisi_no_telp: str | None = None
    sektor_number: int | None = None

    @field_validator("alamat")
    @classmethod
    def alamat_must_not_be_blank(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("alamat tidak boleh kosong")
        return value.strip()

    @field_validator("kelas")
    @classmethod
    def kelas_must_be_known(cls, value: str) -> str:
        if value not in MODEL_CLASSES:
            raise ValueError(
                "kelas harus salah satu dari: " + ", ".join(MODEL_CLASSES)
            )
        return value

    @field_validator("confidence")
    @classmethod
    def confidence_must_be_0_to_1(cls, value: float | None) -> float | None:
        if value is not None and not 0.0 <= value <= 1.0:
            raise ValueError("confidence harus antara 0 dan 1")
        return value


class TicketStatusUpdateRequest(BaseModel):
    status: str


class TicketConfirmRequest(BaseModel):
    """Body PATCH /tickets/{ticket_id}/confirm — konfirmasi pelanggan
    setelah status SELESAI. Hanya boleh saat status SELESAI:
    teratasi=true -> TERKONFIRMASI (final); teratasi=false -> kembali
    ke DALAM_PERJALANAN + pesan otomatis di chat tiket."""

    teratasi: bool


class TicketPhoto(BaseModel):
    """Satu foto dokumentasi perangkat pada tiket (penggantian modem).

    jenis: "sn_lama" (SN ONT sebelum diganti) atau "sn_baru" (SN ONT
    sesudah diganti). sn_tertulis adalah nomor SN yang diketik
    pelanggan/teknisi secara opsional, supaya SN lama vs baru bisa
    dibandingkan. url adalah path relatif file di server."""

    jenis: str
    nama_file: str
    sn_tertulis: str | None = None
    waktu: str
    url: str


class TicketPenutupan(BaseModel):
    """Ringkasan penutupan tiket oleh teknisi — versi pelanggan.

    Hanya berisi yang boleh dilihat pelanggan: gangguan aktual
    (kelas yang sama dengan model + "LAINNYA"), penyebab dan
    tindakan dalam bahasa awam, siapa teknisi yang menutup, dan
    kapan. `catatan_teknisi` TIDAK ada di sini — itu catatan
    internal teknisi dan tidak pernah dikirim ke aplikasi pelanggan
    (dashboard web yang membacanya langsung dari store).
    """

    gangguan_aktual: str
    penyebab: str
    tindakan: str
    ditutup_oleh: str | None = None
    waktu_selesai: str


class TicketCloseRequest(BaseModel):
    """Body PATCH /tickets/{ticket_id}/close — teknisi menutup tiket.

    Hanya boleh saat status TIBA_DI_LOKASI (status tetap berurutan);
    status pindah ke SELESAI dan penutupan tercatat. `catatan_teknisi`
    opsional, internal saja, tidak dikembalikan ke pelanggan."""

    gangguan_aktual: str
    penyebab: str
    tindakan: str
    catatan_teknisi: str | None = None
    ditutup_oleh: str

    @field_validator("gangguan_aktual")
    @classmethod
    def gangguan_must_be_known(cls, value: str) -> str:
        from app.data.tickets_store import GANGGUAN_AKTUAL_CHOICES

        cleaned = (value or "").strip().upper()
        if cleaned not in GANGGUAN_AKTUAL_CHOICES:
            raise ValueError(
                "gangguan_aktual harus salah satu dari: "
                + ", ".join(GANGGUAN_AKTUAL_CHOICES)
            )
        return cleaned

    @field_validator("penyebab", "tindakan")
    @classmethod
    def sebab_laku_must_not_be_blank(cls, value: str) -> str:
        from app.data.tickets_store import MAX_PENYEBAB_TINDAKAN

        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("penyebab dan tindakan tidak boleh kosong")
        if len(cleaned) > MAX_PENYEBAB_TINDAKAN:
            raise ValueError(
                f"penyebab/tindakan maksimal {MAX_PENYEBAB_TINDAKAN} karakter"
            )
        return cleaned

    @field_validator("catatan_teknisi")
    @classmethod
    def catatan_must_fit(cls, value: str | None) -> str | None:
        from app.data.tickets_store import MAX_CATATAN_TEKNISI

        if value is not None and len(value.strip()) > MAX_CATATAN_TEKNISI:
            raise ValueError(
                f"catatan teknisi maksimal {MAX_CATATAN_TEKNISI} karakter"
            )
        return value

    @field_validator("ditutup_oleh")
    @classmethod
    def penutup_must_not_be_blank(cls, value: str) -> str:
        from app.data.tickets_store import MAX_NAMA_PENUTUP

        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("nama teknisi yang menutup tidak boleh kosong")
        if len(cleaned) > MAX_NAMA_PENUTUP:
            raise ValueError(
                f"nama teknisi maksimal {MAX_NAMA_PENUTUP} karakter"
            )
        return cleaned


class TicketStatusEntry(BaseModel):
    status: str
    waktu: str


class TicketResponse(BaseModel):
    """Satu tiket laporan beserta riwayat statusnya.

    `penutupan` terisi kalau tiket sudah ditutup teknisi (status
    SELESAI/TERKONFIRMASI) — ringkasan yang boleh dilihat pelanggan.
    None kalau tiket masih berjalan."""

    ticket_id: str
    service_no: str
    customer_name: str | None
    alamat: str
    sektor: int | None
    kelas: str
    confidence: float | None
    teknisi: Technician | None
    status: str
    riwayat: list[TicketStatusEntry]
    dibuat_pada: str
    penutupan: TicketPenutupan | None = None


class TicketMessage(BaseModel):
    """Satu pesan chat di dalam aplikasi (bukan WhatsApp).

    pengirim hanya "pelanggan" atau "teknisi" — chat ini yang
    menggantikan pertukaran nomor HP, demi privasi kedua pihak.
    """

    pengirim: str
    teks: str
    waktu: str


class TicketMessageCreateRequest(BaseModel):
    """Body POST /tickets/{ticket_id}/messages."""

    pengirim: Literal["pelanggan", "teknisi"]
    teks: str

    @field_validator("teks")
    @classmethod
    def teks_must_not_be_blank(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("teks pesan tidak boleh kosong")
        return value.strip()
