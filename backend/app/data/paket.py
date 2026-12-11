"""Paket internet pelanggan — DATA DUMMY (SIMULASI) saja.

Latar belakang (permintaan IRFAN, 2026-12-10): bot harus bisa
menjelaskan paket pelanggan — mis. paket 50 Mbps idealnya dipakai
maksimal sekitar 8 perangkat — dan aplikasi harus menampilkan
paketnya di data pelanggan.

Kenapa dummy: master data TIDAK PUNYA kolom paket/kecepatan.
Satu-satunya kolom produk, KODE PRODUK, hanya terisi 1 baris dari
20.650 (nilai 'MA10699210110', tidak mengandung info kecepatan).
Jadi paket diturunkan secara deterministik dari nomor internet
(hash SHA-256), sama seperti status sistem di simulation.py —
nomor yang sama selalu mendapat paket yang sama. Aplikasi WAJIB
menampilkan label SIMULASI di samping paket.

Angka "maksimal perangkat" adalah perkiraan praktis (rule of
thumb), BUKAN spesifikasi resmi IndiHome dan bukan batas keras:
makin banyak perangkat aktif bersamaan (streaming, download,
video call), makin terasa lambatnya. Angka ini dipakai bot untuk
menjelaskan kenapa internet terasa lambat pada paket tertentu.

Distribusi dibuat mirip pemakaian umum: 50 dan 100 Mbps paling
banyak, 30 Mbps paling sedikit, 200/300/500 Mbps untuk pemakaian
lebih berat.
"""
import hashlib

# Kecepatan (Mbps) -> maks perangkat yang disarankan + cocok untuk apa.
PAKET_TIERS = {
    30: {
        "maks_perangkat": 5,
        "cocok_untuk": (
            "Browsing, chat, dan streaming HD di 1–2 perangkat."
        ),
    },
    50: {
        "maks_perangkat": 8,
        "cocok_untuk": (
            "Streaming HD di 2–3 perangkat sekaligus, video call, "
            "dan kerja dari rumah."
        ),
    },
    100: {
        "maks_perangkat": 12,
        "cocok_untuk": (
            "Streaming Full HD/4K di 1–2 perangkat, game online, "
            "dan kerja dari rumah."
        ),
    },
    200: {
        "maks_perangkat": 20,
        "cocok_untuk": (
            "Streaming 4K di beberapa perangkat sekaligus, game "
            "online, dan banyak perangkat smart home."
        ),
    },
    300: {
        "maks_perangkat": 30,
        "cocok_untuk": (
            "Rumah dengan banyak perangkat — streaming 4K, game, "
            "dan kerja dari rumah bersamaan."
        ),
    },
    500: {
        "maks_perangkat": 50,
        "cocok_untuk": (
            "Pemakaian berat — banyak perangkat, streaming 4K di "
            "banyak layar, dan upload file besar."
        ),
    },
}

# Bobot distribusi (50 dan 100 Mbps paling umum).
_PAKET_WEIGHTED = [30, 50, 50, 50, 100, 100, 100, 200, 200, 300, 500]


def dummy_paket_for(service_no: str) -> dict:
    """Paket dummy deterministik untuk satu nomor internet.

    Nomor yang sama -> paket yang sama di setiap panggilan.
    Mengembalikan dict yang cocok dengan skema PaketInfo.
    """
    digest = hashlib.sha256(service_no.encode("utf-8")).hexdigest()
    index = int(digest[:8], 16) % len(_PAKET_WEIGHTED)
    kecepatan = _PAKET_WEIGHTED[index]
    tier = PAKET_TIERS[kecepatan]
    return {
        "nama": f"{kecepatan} Mbps",
        "kecepatan_mbps": kecepatan,
        "maks_perangkat": tier["maks_perangkat"],
        "cocok_untuk": tier["cocok_untuk"],
        "sumber": "SIMULASI",
    }


def paket_step_text(paket: dict) -> str:
    """Satu langkah panduan yang menjelaskan paket pelanggan.

    Dipakai di panduan INTERNET_LAMBAT supaya bot menjelaskan
    kenapa internet terasa lambat pada paket tersebut.
    """
    return (
        f"Paket Anda {paket['nama']} — idealnya dipakai maksimal "
        f"sekitar {paket['maks_perangkat']} perangkat. Kalau perangkat "
        f"yang nyambung sudah lebih dari itu, wajar kalau terasa lambat."
    )
