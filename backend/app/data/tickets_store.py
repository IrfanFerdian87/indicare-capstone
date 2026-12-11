"""Penyimpanan tiket laporan (pelacakan progres) — file JSON.

Sengaja file JSON dulu, BUKAN MySQL (itu langkah terpisah nanti).
Satu tiket = satu laporan pelanggan yang sudah melewati triase dan
diputuskan butuh kunjungan teknisi (atau dibuat dari aplikasi).

Format ticket_id: IND-YYYYMMDD-XXXX, berurutan per hari (XXXX mulai
0001 tiap tanggal). Contoh: IND-20261210-0003.

Status yang diizinkan, HARUS berurutan (tidak boleh lompat):
  DITERIMA -> DITUGASKAN -> DALAM_PERJALANAN -> TIBA_DI_LOKASI
  -> SELESAI -> TERKONFIRMASI

TERKONFIRMASI adalah status final: hanya lewat konfirmasi pelanggan
setelah SELESAI (metode confirm()). Kalau pelanggan menjawab
gangguan belum teratasi, status kembali ke DALAM_PERJALANAN dan
sebuah pesan otomatis ditambahkan ke chat tiket, supaya teknisi
menindaklanjuti.

Foto dokumentasi perangkat (penggantian modem) disimpan di
backend/app/data/photos/{ticket_id}/ sebagai file gambar lokal di
server (bukan cloud); metadata-nya ada di field `foto` tiap tiket
(list {jenis, nama_file, sn_tertulis, waktu}).

Setiap perubahan status dicatat ke `riwayat` dengan stempel waktu.
Pesan chat pelanggan-teknisi disimpan di field `pesan` tiap tiket
(list {pengirim, teks, waktu}, urut waktu) — chat di dalam aplikasi
INDICARE, bukan WhatsApp, supaya nomor HP tidak dipertukarkan
(alasan privasi). Tidak ada WebSocket — aplikasi memakai polling.
File ditulis ulang utuh setiap ada perubahan (jumlah tiket demo
kecil, jadi ini cukup); satu threading.Lock melindungi baca-tulis
karena uvicorn bisa melayani beberapa request bersamaan.
"""
import json
import re
import threading
from datetime import datetime
from pathlib import Path

from app.core.config import PROJECT_ROOT

DATA_DIR = PROJECT_ROOT / "backend" / "app" / "data"
TICKETS_FILE = DATA_DIR / "tickets.json"
PHOTOS_DIR = DATA_DIR / "photos"

# Foto: jenis yang diizinkan + batas ukuran file (5 MB).
PHOTO_TYPES = ("sn_lama", "sn_baru")
MAX_PHOTO_BYTES = 5 * 1024 * 1024
# Ekstensi gambar yang diterima sebagai fallback kalau content-type
# dari HP tidak terbaca sebagai image/* (mis. file galeri tanpa
# ekstensi yang dikenal) — perbaikan 2026-12-10 untuk error 422
# "not_image" saat upload dari HP.
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif", ".bmp")

# Status yang diizinkan, dalam urutan yang wajib diikuti.
STATUS_FLOW = [
    "DITERIMA",
    "DITUGASKAN",
    "DALAM_PERJALANAN",
    "TIBA_DI_LOKASI",
    "SELESAI",
    "TERKONFIRMASI",
]

# Label Indonesia untuk tampilan.
STATUS_LABELS = {
    "DITERIMA": "Laporan Diterima",
    "DITUGASKAN": "Teknisi Ditugaskan",
    "DALAM_PERJALANAN": "Teknisi Dalam Perjalanan",
    "TIBA_DI_LOKASI": "Teknisi Tiba di Lokasi",
    "SELESAI": "Selesai",
    "TERKONFIRMASI": "Terkonfirmasi Teratasi",
}

# --- Riwayat / penutupan tiket (ditambahkan 2026-12-11) -------------------
# Saat teknisi menutup tiket (TIBA_DI_LOKASI -> SELESAI), ia mencatat
# hasil akhir pekerjaannya. Data ini disimpan di field `penutupan`
# tiap tiket dan menjadi RIWAYAT perbaikan nomor internet tersebut:
# pelanggan melihat ringkasannya (bahasa awam) di aplikasi, teknisi
# melihat lengkapnya di dashboard web dummy.
#
# ATURAN PENTING: penutupan HANYA untuk ditampilkan — BUKAN fitur
# model. Gangguan aktual, penyebab akhir, dan tindakan teknisi
# dilarang jadi fitur training (aturan anti-sirkular Tahap 3):
# model tetap belajar dari data tiket lama saja. Yang disimpan di
# sini juga berguna sebagai data evaluasi jujur: tebakan model
# (field `kelas` + `confidence`) bisa dibandingkan dengan gangguan
# aktual pilihan teknisi.
#
# Gangguan aktual: kelas yang sama dengan model + "LAINNYA".
GANGGUAN_AKTUAL_CHOICES = (
    "NO_INTERNET",
    "INTERNET_LAMBAT",
    "KONEKSI_TIDAK_STABIL",
    "GANGGUAN_PERANGKAT",
    "LAINNYA",
)

KELAS_LABELS = {
    "NO_INTERNET": "Tidak Ada Internet",
    "INTERNET_LAMBAT": "Internet Lambat",
    "KONEKSI_TIDAK_STABIL": "Koneksi Putus-Nyambung",
    "GANGGUAN_PERANGKAT": "Gangguan Perangkat",
    "LAINNYA": "Lainnya",
}

# Pilihan cepat penyebab (bahasa awam, yang dilihat pelanggan).
# Teknisi boleh menulis sendiri kalau tidak ada yang cocok.
PENYEBAB_PILIHAN = (
    "Kabel putus digigit tikus",
    "Kabel optik putus",
    "Kabel optik tertekuk",
    "Lampu LOS merah",
    "Modem/ONT rusak",
    "ONT perlu diganti",
    "Kabel power longgar",
    "Perangkat pelanggan bermasalah",
    "Gangguan massal area",
    "Sinyal WiFi lemah / jarak",
    "Lainnya",
)

# Pilihan cepat tindakan (bahasa awam, yang dilihat pelanggan).
TINDAKAN_PILIHAN = (
    "Kabel diganti baru",
    "Direset dari sistem",
    "ONT/modem diganti baru",
    "ONT/modem di-restart",
    "Kabel optik diperbaiki",
    "Perangkat pelanggan di-restart",
    "Jaringan WiFi diatur ulang",
    "Menunggu perbaikan area",
    "Lainnya",
)

# Batas panjang teks penutupan (karakter).
MAX_PENYEBAB_TINDAKAN = 200
MAX_CATATAN_TEKNISI = 500
MAX_NAMA_PENUTUP = 100


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class TicketStore:
    """Tiket laporan di file JSON, dimuat sekali saat startup."""

    def __init__(self) -> None:
        self.loaded = False
        self.tickets: dict[str, dict] = {}
        self._lock = threading.Lock()

    def load(self) -> None:
        if TICKETS_FILE.exists():
            with open(TICKETS_FILE, encoding="utf-8") as f:
                data = json.load(f)
            raw = data.get("tickets", {})
            # Bertahan kalau file berisi list kosong (bukan dict) —
            # mis. hasil reset lama yang menulis {"tickets": []}.
            self.tickets = raw if isinstance(raw, dict) else {}
        else:
            self.tickets = {}
        self.loaded = True

    def _save(self) -> None:
        with open(TICKETS_FILE, "w", encoding="utf-8") as f:
            json.dump({"tickets": self.tickets}, f, ensure_ascii=False, indent=2)

    def _next_ticket_id(self, today: str) -> str:
        """Nomor urut hari ini: hitung tiket yang dibuat tanggal `today`."""
        prefix = f"IND-{today}-"
        count = sum(1 for tid in self.tickets if tid.startswith(prefix))
        return f"{prefix}{count + 1:04d}"

    def create(self, fields: dict) -> dict:
        """Buat tiket baru dengan status awal DITERIMA."""
        with self._lock:
            today = datetime.now().astimezone().strftime("%Y%m%d")
            ticket_id = self._next_ticket_id(today)
            now = _now_iso()
            ticket = {
                "ticket_id": ticket_id,
                "service_no": fields["service_no"],
                "customer_name": fields.get("customer_name"),
                "alamat": fields["alamat"],
                "sektor": fields.get("sektor"),
                "kelas": fields["kelas"],
                "confidence": fields.get("confidence"),
                "teknisi": fields.get("teknisi"),
                "status": "DITERIMA",
                "riwayat": [{"status": "DITERIMA", "waktu": now}],
                "pesan": [],
                "foto": [],
                "penutupan": None,
                "dibuat_pada": now,
            }
            self.tickets[ticket_id] = ticket
            self._save()
            return dict(ticket)

    def get(self, ticket_id: str) -> dict | None:
        ticket = self.tickets.get(ticket_id)
        return dict(ticket) if ticket is not None else None

    def list_by_service_no(self, service_no: str) -> list[dict]:
        found = [t for t in self.tickets.values() if t["service_no"] == service_no]
        found.sort(key=lambda t: t["dibuat_pada"], reverse=True)
        return [dict(t) for t in found]

    def advance(self, ticket_id: str, new_status: str) -> tuple[dict | None, str | None]:
        """Pindah ke status berikutnya. Mengembalikan (tiket, pesan error).

        Aturan: status baru harus persis satu langkah setelah status
        saat ini. Lompat status (mis. DITERIMA -> SELESAI) ditolak.
        """
        with self._lock:
            ticket = self.tickets.get(ticket_id)
            if ticket is None:
                return None, "not_found"
            current = ticket["status"]
            if new_status not in STATUS_FLOW:
                return None, "invalid_status"
            if STATUS_FLOW.index(new_status) != STATUS_FLOW.index(current) + 1:
                return None, "skip_not_allowed"
            ticket["status"] = new_status
            ticket["riwayat"].append({"status": new_status, "waktu": _now_iso()})
            self._save()
            return dict(ticket), None

    def next_status(self, ticket_id: str) -> str | None:
        """Status berikutnya yang diizinkan, atau None kalau sudah
        TERKONFIRMASI (final)."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return None
        idx = STATUS_FLOW.index(ticket["status"])
        return STATUS_FLOW[idx + 1] if idx + 1 < len(STATUS_FLOW) else None

    def close(
        self,
        ticket_id: str,
        gangguan_aktual: str,
        penyebab: str,
        tindakan: str,
        catatan_teknisi: str | None,
        ditutup_oleh: str,
    ) -> tuple[dict | None, str | None]:
        """Tutup tiket oleh teknisi: TIBA_DI_LOKASI -> SELESAI.

        Teknisi mencatat hasil akhir pekerjaannya: gangguan aktual
        yang ditemukan (kelas yang sama dengan model + "LAINNYA"),
        penyebab dan tindakan dalam bahasa awam (yang nanti dilihat
        pelanggan di riwayat), catatan internal (HANYA untuk teknisi
        — tidak pernah dikirim ke aplikasi pelanggan), dan siapa yang
        menutup. Status pindah ke SELESAI; pelanggan lalu
        mengonfirmasi (TERKONFIRMASI) atau menolak (kembali ke
        DALAM_PERJALANAN) lewat confirm() seperti biasa.

        Mengembalikan (tiket, pesan error). Error: "not_found" kalau
        tiket tidak ada; "not_tiba" kalau status saat ini bukan
        TIBA_DI_LOKASI (penutupan hanya dari sana — status tetap
        harus berurutan); "invalid_gangguan" kalau gangguan aktual
        tidak dikenal; "empty_field" kalau penyebab/tindakan/
        ditutup_oleh kosong; "too_long" kalau ada teks yang
        melewati batas panjang.
        """
        with self._lock:
            ticket = self.tickets.get(ticket_id)
            if ticket is None:
                return None, "not_found"
            if ticket["status"] != "TIBA_DI_LOKASI":
                return None, "not_tiba"
            gangguan = (gangguan_aktual or "").strip().upper()
            if gangguan not in GANGGUAN_AKTUAL_CHOICES:
                return None, "invalid_gangguan"
            sebab = (penyebab or "").strip()
            laku = (tindakan or "").strip()
            penutup = (ditutup_oleh or "").strip()
            catatan = (catatan_teknisi or "").strip()
            if not sebab or not laku or not penutup:
                return None, "empty_field"
            if (
                len(sebab) > MAX_PENYEBAB_TINDAKAN
                or len(laku) > MAX_PENYEBAB_TINDAKAN
                or len(penutup) > MAX_NAMA_PENUTUP
                or len(catatan) > MAX_CATATAN_TEKNISI
            ):
                return None, "too_long"
            now = _now_iso()
            ticket["status"] = "SELESAI"
            ticket["riwayat"].append({"status": "SELESAI", "waktu": now})
            ticket["penutupan"] = {
                "gangguan_aktual": gangguan,
                "penyebab": sebab,
                "tindakan": laku,
                "catatan_teknisi": catatan or None,
                "ditutup_oleh": penutup,
                "waktu_selesai": now,
            }
            self._save()
            return dict(ticket), None

    def list_closed_by_service_no(self, service_no: str) -> list[dict]:
        """Riwayat perbaikan satu nomor internet: tiket-tiket yang
        sudah ditutup teknisi (punya `penutupan`), urut terbaru dulu.
        Dipakai aplikasi untuk kartu "Riwayat perbaikan sebelumnya"
        di langkah 1 dan layar Lacak Laporan."""
        found = [
            t
            for t in self.tickets.values()
            if t["service_no"] == service_no and t.get("penutupan")
        ]
        found.sort(
            key=lambda t: t["penutupan"]["waktu_selesai"], reverse=True
        )
        return [dict(t) for t in found]

    def confirm(
        self, ticket_id: str, teratasi: bool
    ) -> tuple[dict | None, str | None]:
        """Konfirmasi pelanggan setelah status SELESAI.

        teratasi=True  -> TERKONFIRMASI (status final, tiket tertutup).
        teratasi=False -> kembali ke DALAM_PERJALANAN + pesan otomatis
        di chat tiket ("Pelanggan melaporkan gangguan belum teratasi,
        mohon tindak lanjut.") supaya teknisi menindaklanjuti.

        Mengembalikan (tiket, pesan error). Error: "not_found" kalau
        tiket tidak ada; "not_selesai" kalau status saat ini bukan
        SELESAI (konfirmasi hanya bisa dilakukan dari SELESAI).
        """
        with self._lock:
            ticket = self.tickets.get(ticket_id)
            if ticket is None:
                return None, "not_found"
            if ticket["status"] != "SELESAI":
                return None, "not_selesai"
            now = _now_iso()
            if teratasi:
                ticket["status"] = "TERKONFIRMASI"
                ticket["riwayat"].append(
                    {"status": "TERKONFIRMASI", "waktu": now}
                )
            else:
                ticket["status"] = "DALAM_PERJALANAN"
                ticket["riwayat"].append(
                    {"status": "DALAM_PERJALANAN", "waktu": now}
                )
                ticket.setdefault("pesan", []).append(
                    {
                        "pengirim": "pelanggan",
                        "teks": (
                            "Pelanggan melaporkan gangguan belum "
                            "teratasi, mohon tindak lanjut."
                        ),
                        "waktu": now,
                    }
                )
            self._save()
            return dict(ticket), None

    def save_photo(
        self,
        ticket_id: str,
        jenis: str,
        sn_tertulis: str | None,
        content: bytes,
        filename: str,
        content_type: str | None,
    ) -> tuple[dict | None, str | None]:
        """Simpan satu foto dokumentasi perangkat ke tiket.

        Validasi: tiket harus ada; jenis harus "sn_lama"/"sn_baru";
        file harus gambar (content-type image/*); ukuran maks 5 MB.
        File disimpan lokal di backend/app/data/photos/{ticket_id}/
        dengan nama yang diamankan (anti path traversal). Metadata
        dicatat di field `foto` tiket.

        Mengembalikan (metadata foto, pesan error). Error: "not_found",
        "bad_jenis", "not_image", "too_large".
        """
        if jenis not in PHOTO_TYPES:
            return None, "bad_jenis"
        ext_ok = Path(filename or "").suffix.lower() in IMAGE_EXTENSIONS
        if not (content_type or "").startswith("image/") and not ext_ok:
            return None, "not_image"
        if len(content) > MAX_PHOTO_BYTES:
            return None, "too_large"
        with self._lock:
            ticket = self.tickets.get(ticket_id)
            if ticket is None:
                return None, "not_found"
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename or "foto").name)
            if not safe or safe in (".", ".."):
                safe = "foto.jpg"
            stamp = datetime.now().astimezone().strftime("%Y%m%d%H%M%S")
            stored = f"{jenis}_{stamp}_{safe}"
            folder = PHOTOS_DIR / ticket_id
            folder.mkdir(parents=True, exist_ok=True)
            (folder / stored).write_bytes(content)
            photo = {
                "jenis": jenis,
                "nama_file": stored,
                "sn_tertulis": (sn_tertulis or "").strip() or None,
                "waktu": _now_iso(),
            }
            ticket.setdefault("foto", []).append(photo)
            self._save()
            return dict(photo), None

    def get_photos(self, ticket_id: str) -> list[dict] | None:
        """Daftar metadata foto tiket, urut waktu. None kalau tiket
        tidak ada."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return None
        return [dict(p) for p in ticket.get("foto", [])]

    def photo_path(self, ticket_id: str, nama_file: str) -> Path | None:
        """Path file foto yang aman (di dalam folder tiket itu
        sendiri). None kalau nama file tidak aman / tiket tidak ada /
        file tidak ada."""
        if self.tickets.get(ticket_id) is None:
            return None
        if not nama_file or "/" in nama_file or "\\" in nama_file:
            return None
        if nama_file in (".", ".."):
            return None
        path = PHOTOS_DIR / ticket_id / nama_file
        return path if path.is_file() else None

    def add_message(self, ticket_id: str, pengirim: str, teks: str) -> dict | None:
        """Tambah satu pesan chat ke tiket. Mengembalikan pesan yang
        disimpan, atau None kalau tiket tidak ada."""
        with self._lock:
            ticket = self.tickets.get(ticket_id)
            if ticket is None:
                return None
            message = {
                "pengirim": pengirim,
                "teks": teks,
                "waktu": _now_iso(),
            }
            ticket.setdefault("pesan", []).append(message)
            self._save()
            return dict(message)

    def get_messages(self, ticket_id: str) -> list[dict] | None:
        """Daftar pesan tiket, urut waktu. None kalau tiket tidak ada."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return None
        return [dict(m) for m in ticket.get("pesan", [])]


ticket_store = TicketStore()
