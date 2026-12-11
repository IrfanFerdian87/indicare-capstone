"""Pemeriksaan sistem — DATA DUMMY (SIMULASI) saja.

Latar belakang (keputusan IRFAN, 2026-12-10): akses ke sistem
jaringan/assurance asli TIDAK BOLEH dilakukan di capstone ini
(larangan perusahaan; akses asli butuh VPN GlobalProtect yang
harus aktif terus). Jadi endpoint /system-status mengembalikan
nilai contoh yang diturunkan secara deterministik dari nomor
internet (hash SHA-256) — BUKAN pengukuran jaringan nyata.
Halaman web dummy GET /dummy-dashboard menampilkan data yang
sama, supaya dosen bisa melihat "sistem" yang dibaca aplikasi.

Arsitektur ini sengaja dibuat supaya nanti tinggal ganti endpoint
dummy dengan endpoint sistem asli (kontrak respons sama) begitu
ada otorisasi perusahaan + GlobalProtect — tidak ada klaim bahwa
ini data jaringan nyata.

Aturan yang dijaga:
- Nilai sama untuk nomor yang sama di setiap panggilan (kecuali
  stempel waktu "simulated_at" yang dihitung dari jam server saat
  request).
- Nilai masuk akal untuk demo: status jalur Normal (70%) atau
  Terganggu (30%); redaman -27,0..-15,1 dBm (lebih buruk saat
  Terganggu); sinkronisasi terakhir 5-55 menit lalu.
- ODP terdekat SELALU null ("tidak tersedia"): dataset yang
  dipakai (master data) tidak punya kolom ODP. Jangan dikarang.
- Response selalu membawa label "SIMULASI" + catatan yang
  menjelaskan bahwa ini data contoh, bukan pengukuran nyata.
  Aplikasi WAJIB menampilkan label itu.
- Endpoint ini tidak membaca status jaringan apa pun dan tidak
  memakai hasil dummy ini sebagai fitur model.
"""
import hashlib
from datetime import datetime, timedelta


def _hash_int(service_no: str) -> int:
    digest = hashlib.sha256(service_no.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def simulate_system_status(service_no: str, pelanggan_ditemukan: bool) -> dict:
    """Nilai dummy deterministik untuk satu nomor internet."""
    h = _hash_int(service_no)
    status = "Terganggu" if h % 10 < 3 else "Normal"
    if status == "Terganggu":
        redaman = -27.0 + (h % 60) / 10.0  # -27,0 .. -21,1 dBm
    else:
        redaman = -21.0 + (h % 60) / 10.0  # -21,0 .. -15,1 dBm
    menit_lalu = 5 + (h % 51)  # 5..55 menit
    now = datetime.now().astimezone()
    last_sync = now - timedelta(minutes=menit_lalu)
    return {
        "service_no": service_no,
        "label": "SIMULASI",
        "status_jalur": status,
        "odp_terdekat": None,
        "redaman_dbm": round(redaman, 1),
        "sinkronisasi_terakhir": last_sync.isoformat(timespec="minutes"),
        "sinkronisasi_menit_lalu": menit_lalu,
        "simulated_at": now.isoformat(timespec="seconds"),
        "pelanggan_ditemukan": pelanggan_ditemukan,
        "catatan": (
            "SIMULASI — data contoh untuk demo, bukan pengukuran "
            "jaringan nyata. Nilai diturunkan dari nomor internet "
            "agar tetap sama di setiap pengecekan. Integrasi ke "
            "sistem assurance asli butuh otorisasi perusahaan dan "
            "VPN GlobalProtect, dan sengaja tidak dilakukan di "
            "capstone ini."
        ),
    }
