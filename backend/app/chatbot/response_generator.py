"""INDICARE Backend API — response generator (template per kelas).

Panduan di bawah ini diambil dari Tahap 1 Bagian 4.5 (panduan
pemeriksaan awal per kategori). Ini template sederhana, BUKAN
diagnosis final dan BUKAN hasil pemeriksaan teknisi.

Aturan dari Tahap 1 yang dijaga di sini:
- Bahasa Indonesia sederhana, kalimat pendek.
- Setiap jawaban disertai pernyataan bahwa ini klasifikasi AWAL
  dan teknisi tetap menjadi konfirmasi final (NF2).
- Tidak mengarang penyebab teknis, nilai ONU Rx, status link,
  ODP, atau ODC.

Kalimat PEMBUKA (ditambahkan 2026-12-10 karena jawaban bot terasa
"template banget", diperbanyak 2026-12-11): enam varian per kelas,
berbahasa santai seperti customer service sungguhan. Ini HANYA
pembingkaian — isi langkah panduan di bawah tetap persis Tahap 1,
tidak ada saran teknis baru, tidak ada penyebab yang dikarang.
Varian dipilih secara deterministik dari teks keluhan (hash SHA-256),
jadi keluhan yang sama selalu mendapat pembuka yang sama.

Varian langkah panduan (ditambahkan 2026-12-11): setiap langkah
punya DUA redaksi dengan isi dan urutan yang SAMA persis seperti
Tahap 1 §4.5 — hanya cara menyampaikannya yang berbeda. Redaksi
dipilih deterministik dari teks keluhan + nomor langkah, jadi
keluhan yang sama selalu mendapat redaksi yang sama. Tidak ada
saran teknis baru, tidak ada penyebab yang dikarang.
"""
import hashlib

DISCLAIMER = (
    "Ini adalah klasifikasi awal dari chatbot berdasarkan teks keluhan, "
    "bukan diagnosis final. Teknisi tetap menjadi konfirmasi final."
)

GUIDANCE = {
    # Ditulis ulang 2026-12-10 ke bahasa yang lebih natural seperti CS
    # sungguhan (IRFAN: "jawabannya masih kaku"). Isi dan urutan
    # langkahnya TETAP Tahap 1 §4.5 — tidak ada saran teknis baru,
    # tidak ada penyebab yang dikarang. Yang berubah hanya cara
    # menyampaikannya: "coba ... dulu", pertanyaan ringan, dan
    # penghubung yang mengalir, bukan daftar perintah kaku.
    # 2026-12-11: tiap langkah punya 2 redaksi (A/B), isi sama.
    "NO_INTERNET": {
        "title": "Tidak ada internet sama sekali",
        "steps": [
            [
                "Coba lihat dulu lampu di modem/ONT-nya — lampu power dan internetnya nyala nggak?",
                "Pertama, lihat lampu modem/ONT-nya dulu — lampu power sama internetnya hidup atau mati?",
            ],
            [
                "Terus cek kabel power sama kabel optiknya, pastikan nggak longgar atau ketekuk.",
                "Lalu pastikan kabel power dan kabel optiknya terpasang kencang, tidak longgar atau tertekuk.",
            ],
            [
                "Kalau sudah, coba restart modem/ONT-nya, lalu tunggu 2–3 menit sampai lampunya stabil.",
                "Kalau sudah dicek, restart modem/ONT-nya dan tunggu 2–3 menit sampai lampunya stabil lagi.",
            ],
            [
                "Terakhir, coba perhatikan: semua perangkat kena, atau cuma satu aja?",
                "Terakhir, perhatikan apakah semua perangkat ikut kena atau hanya satu perangkat saja?",
            ],
        ],
    },
    "INTERNET_LAMBAT": {
        "title": "Internet lambat",
        "steps": [
            [
                "Coba hitung dulu, ada berapa perangkat yang lagi nyambung ke WiFi sekarang?",
                "Pertama, hitung dulu berapa perangkat yang sedang terhubung ke WiFi saat ini?",
            ],
            [
                "Kalau lagi ada yang streaming atau download di perangkat lain, coba dijeda dulu sebentar.",
                "Kalau ada perangkat lain yang sedang streaming atau mengunduh, coba dijeda dulu.",
            ],
            [
                "Terus coba restart routernya, lalu tes lagi dari satu perangkat yang dekat dengan router.",
                "Lalu restart routernya, kemudian coba lagi dari satu perangkat yang posisinya dekat dengan router.",
            ],
            [
                "Kalau masih pelan, coba deketin dulu ke router — buat mastiin bukan karena jarak atau sinyal WiFi-nya.",
                "Kalau masih lambat, coba mendekat ke router dulu — untuk memastikan bukan karena jarak atau sinyal WiFi.",
            ],
        ],
    },
    "KONEKSI_TIDAK_STABIL": {
        "title": "Koneksi putus-nyambung",
        "steps": [
            [
                "Coba ingat-ingat, putusnya itu kapan aja — pas hujan, jam-jam tertentu, atau pas lagi ngapain?",
                "Pertama, coba ingat kapan putusnya terjadi — apakah saat hujan, jam tertentu, atau saat melakukan hal tertentu?",
            ],
            [
                "Terus cek kabel ke modem/ONT-nya, pastikan nggak longgar.",
                "Lalu cek kabel yang menuju modem/ONT, pastikan terpasang dengan kencang.",
            ],
            [
                "Coba restart modem/ONT-nya, lalu perhatiin masih putus-putus lagi atau nggak.",
                "Kemudian restart modem/ONT-nya dan perhatikan apakah koneksinya masih putus-putus.",
            ],
            [
                "Kalau ada kabel LAN, boleh dicoba colok langsung — buat mastiin masalahnya bukan di WiFi-nya aja.",
                "Kalau ada kabel LAN, coba sambungkan langsung — untuk memastikan masalahnya bukan hanya di WiFi.",
            ],
        ],
    },
    "GANGGUAN_PERANGKAT": {
        "title": "Kemungkinan gangguan pada perangkat",
        "steps": [
            [
                "Coba cek dulu, masalahnya cuma di satu perangkat atau di semuanya?",
                "Pertama, cek apakah masalahnya hanya di satu perangkat atau di semua perangkat?",
            ],
            [
                "Kalau cuma satu, coba restart dulu perangkatnya — HP, laptop, atau STB-nya.",
                "Kalau hanya satu perangkat, restart dulu perangkat tersebut — HP, laptop, atau STB.",
            ],
            [
                "Terus coba 'lupakan jaringan' WiFi-nya di perangkat itu, lalu sambung ulang dari awal.",
                "Lalu coba lupakan jaringan WiFi di perangkat itu, kemudian sambungkan ulang dari awal.",
            ],
            [
                "Kalau perangkat lain normal-normal aja, kemungkinan besar memang perangkat itu yang bermasalah.",
                "Kalau perangkat lain berjalan normal, kemungkinan besar masalahnya memang ada di perangkat tersebut.",
            ],
        ],
    },
}

# Dipakai kalau keyakinan model rendah: jangan memaksakan jawaban,
# minta info lanjutan sesuai Tahap 1 (F4: hanya tanya yang relevan
# dan belum tersedia).
FOLLOW_UP_QUESTION = (
    "Keyakinan hasil ini masih rendah, jadi saya belum bisa memastikan. "
    "Boleh diceritakan lebih detail? Misalnya: apakah semua perangkat "
    "terdampak atau hanya satu perangkat, dan apakah lampu di modem/ONT "
    "menyala normal, mati, atau berkedip?"
)


def _variant_index(seed: str, count: int) -> int:
    """Pilih indeks varian secara deterministik dari sebuah seed
    teks (SHA-256). Seed yang sama -> indeks yang sama."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % count


def build_guidance(
    predicted_class: str, paket: dict | None = None, summary: str = ""
) -> dict:
    template = GUIDANCE[predicted_class]
    normalized = " ".join(summary.lower().split())
    steps = [
        variants[_variant_index(f"{normalized}|langkah-{i}", len(variants))]
        for i, variants in enumerate(template["steps"])
    ]
    # Kalau kelasnya INTERNET_LAMBAT dan paket pelanggan diketahui,
    # sisipkan penjelasan paket setelah langkah pertama ("hitung dulu
    # ada berapa perangkat...") — jadi bot menjelaskan kenapa internet
    # terasa lambat pada paket tersebut, mis. 50 Mbps idealnya
    # maksimal sekitar 8 perangkat. Paket adalah data dummy
    # (SIMULASI), bukan data langganan nyata.
    if predicted_class == "INTERNET_LAMBAT" and paket is not None:
        from app.data.paket import paket_step_text

        steps.insert(1, paket_step_text(paket))
    return {
        "title": template["title"],
        "steps": steps,
        "note": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# Kalimat pembuka — 6 varian per kelas, nada santai seperti CS sungguhan.
# Hanya empati + pembingkaian; tidak ada klaim penyebab, tidak ada saran
# teknis baru, tidak ada nilai jaringan. Dipilih deterministik dari
# teks keluhan (SHA-256) supaya keluhan yang sama jawabannya konsisten.
# ---------------------------------------------------------------------------

PEMBUKA = {
    "NO_INTERNET": [
        "Wah, internet mati total memang bikin repot ya — kerjaan dan hiburan jadi ketahan semua.",
        "Saya paham, kalau internet tiba-tiba mati itu memang mengganggu banget.",
        "Duh, lagi butuh-butuhnya malah tidak ada internet sama sekali ya.",
        "Internet mati total ya — saya bantu cek bareng-bareng, pelan-pelan aja.",
        "Tenang, kita urus sama-sama. Saya paham kalau lagi begini rasanya serba terhambat.",
        "Waduh, tidak ada internet sama sekali memang bikin semua rencana berantakan ya.",
    ],
    "INTERNET_LAMBAT": [
        "WiFi lemot itu memang menyebalkan, apalagi pas lagi streaming atau kerja.",
        "Saya paham — internet yang lambat itu bikin semua jadi serba nunggu.",
        "Kalau internet jalannya pelan begini memang bikin kesal ya.",
        "Saya paham, internet lambat itu rasanya seperti nunggu yang tidak datang-datang.",
        "Lemot begini memang bikin emosi ya, apalagi kalau lagi buru-buru.",
        "Oke, kita cari tahu sama-sama kenapa jalannya jadi pelan.",
    ],
    "KONEKSI_TIDAK_STABIL": [
        "Putus-nyambung terus memang yang paling bikin pusing ya — lagi enak-enaknya malah keputus.",
        "Koneksi yang tidak stabil memang mengganggu, apalagi kalau lagi meeting atau main game.",
        "Saya paham, internet yang kadang ada kadang hilang itu bikin tidak nyaman.",
        "Saya paham, sinyal yang hilang-timbul itu bikin tidak bisa fokus.",
        "Putus-nyambung memang yang paling susah ditebak ya — kadang lancar, kadang hilang.",
        "Tenang, kita cek bareng-bareng polanya seperti apa.",
    ],
    "GANGGUAN_PERANGKAT": [
        "Kalau masalahnya di perangkat, biasanya memang bikin bingung karena internetnya sendiri kadang masih jalan.",
        "Saya paham — sudah dicek sana-sini tapi tetap tidak beres, memang bikin jengkel.",
        "Duh, perangkat yang bermasalah itu memang merepotkan ya, apalagi kalau sedang dibutuhkan.",
        "Saya paham, kalau perangkatnya yang rewel memang rasanya seperti tebak-tebakan.",
        "Oke, kita telusuri sama-sama — apakah masalahnya di satu perangkat atau semuanya.",
        "Perangkat bermasalah itu memang bikin pusing ya, apalagi kalau yang lain normal.",
    ],
}


PEMBUKA_RENDAH = [
    "Baik, saya catat dulu keluhannya ya — biar saya pahami situasinya.",
    "Oke, terima kasih sudah cerita. Saya coba pahami dulu keluhan Anda.",
    "Siap, saya tampung dulu keluhannya — nanti kita pastikan sama-sama.",
    "Baik, saya dengarkan dulu keluhannya ya.",
    "Oke, saya catat — boleh diceritakan sedikit lagi supaya saya tidak salah paham?",
    "Siap, saya pahami dulu situasinya sebelum kita lanjut.",
]


def pick_pembuka(
    predicted_class: str, summary: str, confidence: float = 1.0
) -> str:
    """Pilih satu varian pembuka, deterministik dari teks keluhan
    (SHA-256 dari teks yang dinormalisasi). Keluhan yang sama ->
    varian yang sama; keluhan berbeda bisa mendapat varian lain.

    Kalau keyakinan rendah (< 0.50, sama dengan ambang follow-up di
    config), JANGAN pakai pembuka per kelas — pembuka itu mengasumsikan
    gejala tertentu ("internet tiba-tiba mati", "WiFi lemot") padahal
    keluhan pengguna belum tentu begitu. Pakai pembuka netral supaya
    bot tidak terkesan mengarang keluhan pengguna.
    """
    variants = (
        PEMBUKA_RENDAH if confidence < 0.50 else PEMBUKA[predicted_class]
    )
    normalized = " ".join(summary.lower().split())
    index = _variant_index(normalized, len(variants))
    return variants[index]
