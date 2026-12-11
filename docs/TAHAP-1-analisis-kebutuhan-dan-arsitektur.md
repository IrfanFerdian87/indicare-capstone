# INDICARE — TAHAP 1: Analisis Kebutuhan AI Chatbot dan Arsitektur Sistem

Judul penelitian: **"Integrasi Model Machine Learning Berbasis Random Forest pada Aplikasi Mobile untuk Klasifikasi dan Penanganan Gangguan IndiHome."**
Nama aplikasi: **INDICARE**
Tanggal Tahap 1: 2026-12-02
Status: **Selesai — menunggu persetujuan untuk Tahap 2**

> Catatan penting: Laporan capstone dan file MASTER DATA 2026 belum terlihat di chat ini.
> Tahap 1 ini disusun dari brief proyek yang diberikan. Tidak ada jumlah dataset,
> tidak ada nilai accuracy / precision / recall / F1-score, dan tidak ada data
> training yang dikarang. Semua angka itu baru diisi di Tahap 2–5 setelah file
> aslinya diterima dan diaudit.

---

## 1. Analisis Kebutuhan Chatbot

### 1.1 Tujuan sistem
Membantu pelanggan IndiHome menyampaikan keluhan dalam Bahasa Indonesia
sehari-hari, mengumpulkan gejala secara bertahap, melakukan klasifikasi
awal dengan Random Forest, lalu memberikan penjelasan sederhana dan panduan
pemeriksaan awal — bukan diagnosis final.

### 1.2 Aktor
| Aktor | Peran |
|---|---|
| Pelanggan IndiHome | Mengetik keluhan, menjawab pertanyaan lanjutan, menerima hasil klasifikasi dan panduan, memilih buat tiket atau tidak |
| Teknisi / petugas lapangan | Menerima tiket hasil chatbot (di luar chatbot), mengonfirmasi penyebab final di lapangan |
| Admin / peneliti | Mengelola data, melatih dan mengevaluasi model, melihat riwayat laporan dan prediksi |

### 1.3 Kebutuhan fungsional (F)
- **F1 — Sapaan dan pembukaan:** chatbot menyapa, menjelaskan bahwa ini klasifikasi awal, bukan diagnosis final, dan meminta penjelasan gangguan.
- **F2 — Input bebas Bahasa Indonesia:** pelanggan bisa mengetik keluhan bebas, tidak harus memilih dari menu saja.
- **F3 — Pemahaman konteks awal:** sistem mengekstrak petunjuk awal (misalnya: tidak ada internet sama sekali / lambat / putus-putus / perangkat bermasalah).
- **F4 — Pertanyaan lanjutan bertahap:** hanya menanyakan informasi yang belum tersedia dan relevan dengan keluhan awal. Tidak memaksakan semua pertanyaan ke semua orang.
- **F5 — Manajemen konteks sesi:** jawaban sebelumnya diingat selama sesi, tidak ditanyakan ulang.
- **F6 — Validasi kelengkapan:** sebelum klasifikasi, sistem memeriksa apakah fitur minimum sudah lengkap. Jika belum, kembali ke F4.
- **F7 — Ekstraksi fitur terstruktur:** jawaban diubah menjadi fitur numerik / kategorikal yang sudah ditentukan di Tahap 3.
- **F8 — Klasifikasi Random Forest:** fitur dikirim ke model, model mengembalikan 1 dari 4 kelas + probabilitas per kelas.
- **F9 — Penjelasan hasil:** kategori ditampilkan dengan bahasa sederhana, disertai tingkat keyakinan dan batasan prediksi.
- **F10 — Panduan penanganan awal:** rekomendasi pemeriksaan dasar yang sesuai kategori, misalnya restart ONT / router, cek kabel, cek satu perangkat vs semua perangkat.
- **F11 — Jalur LAINNYA:** jika keluhan tidak cocok ke 4 kelas, chatbot mengarahkan ke pelaporan alternatif, bukan memaksakan masuk ke salah satu kelas.
- **F12 — Penawaran tiket:** setelah panduan, chatbot menawarkan pembuatan tiket jika masalah belum selesai.
- **F13 — Penyimpanan:** akun, sesi (jika diperlukan), laporan, hasil prediksi, dan riwayat penanganan disimpan di MySQL.

### 1.4 Kebutuhan non-fungsional (NF)
- **NF1 — Bahasa:** Bahasa Indonesia sehari-hari, kalimat pendek, tidak memakai istilah teknis tanpa penjelasan (ONT, ODP, ONU dijelaskan bila muncul).
- **NF2 — Kejujuran batasan:** setiap hasil prediksi disertai pernyataan bahwa ini klasifikasi awal dan teknisi tetap menjadi konfirmasi final. Tidak mengklaim akses real-time ke iBooster, tidak mengarang nilai ONU Rx, status link, ODP, atau ODC.
- **NF3 — Privasi:** NIK, nomor pelanggan, nomor telepon, alamat, dan serial number TIDAK dipakai sebagai fitur Random Forest.
- **NF4 — Respons:** percakapan harus terasa bertahap dan tidak membanjiri pelanggan dengan banyak pertanyaan sekaligus (maksimal 1 pertanyaan per giliran, kecuali konfirmasi singkat).
- **NF5 — Keterpisahan modul:** chatbot, preprocessing, model, dan API dipisah agar mudah diuji dan dikembangkan (lihat Bagian 5).
- **NF6 — Keterlacakan:** setiap prediksi bisa dilacak kembali ke fitur input dan versi model yang dipakai.

### 1.5 Batasan yang disepakati
- Chatbot bukan pengganti Random Forest. LLM generatif (jika dipakai) hanya boleh membantu interaksi bahasa, bukan menjadi model utama klasifikasi.
- Tidak mengambil data internal Telkom secara otomatis.
- Tidak memakai hasil pemeriksaan teknisi, penyebab final, atau status penyelesaian sebagai fitur prediksi awal — itu data leakage.

---

## 2. Arsitektur AI

```
Flutter Mobile App
        |
        |  HTTPS / JSON (chat, laporan, tiket)
        v
FastAPI Backend
        |
        v
INDICARE Chatbot Engine
        |
        +---- Conversation Manager  (state sesi, konteks, giliran)
        |
        +---- Input Validation      (lengkap? valid? perlu tanya lagi?)
        |
        +---- Feature Extraction    (teks -> fitur terstruktur)
        |
        v
Random Forest Classifier  (scikit-learn, model tersimpan .pkl)
        |
        v
Prediction Result  (kelas + probabilitas per kelas)
        |
        v
Response Generator  (bahasa sederhana + panduan per kategori)
        |
        v
Chatbot Response to Customer

MySQL: akun, sesi (jika perlu), laporan, hasil prediksi, riwayat penanganan
```

### Penjelasan tiap komponen
- **Flutter:** hanya UI dan pengiriman pesan ke API. Tidak ada logika klasifikasi di HP.
- **FastAPI:** satu pintu masuk. Endpoint chat, laporan, dan tiket. Validasi request, autentikasi, logging.
- **Conversation Manager:** menyimpan state per sesi: keluhan awal, jawaban yang sudah dikumpulkan, fitur yang masih kosong, tahap percakapan.
- **Input Validation:** memeriksa jawaban pelanggan. Contoh: jumlah perangkat harus angka, jawaban ya/tidak harus jelas. Jika ambigu, minta klarifikasi singkat, jangan langsung menebak.
- **Feature Extraction:** aturan / kamus gejala Bahasa Indonesia + mapping jawaban ke fitur. Di Tahap 3, mapping ini diformalkan menjadi daftar fitur final. Di Tahap 1, ini masih berupa rancangan, bukan kode final.
- **Random Forest Classifier:** model scikit-learn yang dilatih di Tahap 4, disimpan, dan dimuat oleh backend. Backend tidak melatih ulang saat chat berjalan.
- **Response Generator:** template per kategori + penjelasan probabilitas. Tidak mengarang penyebab teknis yang tidak ada di data.

### Aliran data (ringkas)
1. Pesan pelanggan -> FastAPI -> Conversation Manager.
2. Conversation Manager memutuskan: tanya lanjutan, atau sudah cukup untuk klasifikasi.
3. Jika cukup: Feature Extraction -> Random Forest -> Prediction Result.
4. Response Generator menyusun jawaban -> FastAPI -> Flutter.
5. Laporan + prediksi disimpan ke MySQL.

---

## 3. Diagram Alur Percakapan

```
[MULAI]
   |
   v
1. Sapa pelanggan + jelaskan ini klasifikasi awal
   |
   v
2. Minta pelanggan menjelaskan gangguan (teks bebas)
   |
   v
3. Identifikasi keluhan awal
   |  (tidak ada internet / lambat / putus-putus / perangkat)
   v
4. Ada informasi yang belum tersedia dan relevan?
   |-- YA --> 5. Ajukan 1 pertanyaan lanjutan
   |              |
   |              v
   |           Kumpulkan jawaban, update konteks sesi
   |              |
   |              +--> kembali ke 4
   |
   |-- TIDAK --> 6. Validasi kelengkapan input
                  |
                  |-- BELUM LENGKAP --> kembali ke 5
                  |
                  |-- LENGKAP --> 7. Ubah jawaban jadi fitur model
                                   |
                                   v
                                8. Kirim fitur ke Random Forest
                                   |
                                   v
                                9. Terima hasil klasifikasi
                                   |
                                   v
                               10. Tampilkan kategori prediksi
                                   + penjelasan sederhana
                                   + tingkat keyakinan
                                   + batasan prediksi
                                   |
                                   v
                               11. Sampaikan panduan pemeriksaan awal
                                   sesuai kategori
                                   |
                                   v
                               12. Masalah selesai?
                                   |-- YA --> Tutup, simpan riwayat
                                   |
                                   |-- BELUM --> Tawarkan pembuatan tiket
                                                 |
                                                 v
                                              [SELESAI / TIKET DIBUAT]

Jalur khusus (kapan saja):
- Keluhan tidak cocok ke 4 kelas -> jalur LAINNYA (pelaporan alternatif),
  jangan dipaksakan ke salah satu kelas Random Forest.
- Pelanggan tidak paham istilah -> chatbot menjelaskan dengan bahasa sederhana,
  lalu mengulang pertanyaan dengan contoh.
- Pelanggan berhenti di tengah -> sesi disimpan, bisa dilanjutkan.
```

### Contoh pertanyaan lanjutan (hanya jika relevan)
- Apakah internet tidak bisa dipakai sama sekali, atau masih bisa terhubung tapi lambat?
- Apakah koneksi sering terputus-putus?
- Apakah semua perangkat terdampak, atau hanya satu perangkat?
- Berapa jumlah perangkat yang terhubung?
- Apakah gangguan muncul saat streaming / main game / aktivitas tertentu?
- Apakah lampu di ONT / router menyala normal, mati, atau berkedip? (hanya jika pelanggan menyebut perangkat)

Prinsip: pertanyaan mengikuti keluhan awal. Contoh: kalau pelanggan sudah bilang "tidak ada internet sama sekali", jangan tanya lagi "apakah lambat?".

---

## 4. Rancangan Integrasi Random Forest

### 4.1 Kontrak model (interface)
- **Input:** satu vektor fitur terstruktur, dengan urutan dan tipe yang sama persis seperti saat training. Daftar final ditetapkan di Tahap 3 setelah audit dataset.
- **Output:** 
  - `predicted_class`: satu dari `NO_INTERNET`, `INTERNET_LAMBAT`, `KONEKSI_TIDAK_STABIL`, `GANGGUAN_PERANGKAT`
  - `probabilities`: probabilitas tiap kelas (untuk menjelaskan keyakinan)
  - `model_version`: versi model yang dipakai
- **Aturan:** backend memuat model dari file (misalnya `random_forest_v1.pkl`) saat startup. Tidak ada training di dalam request chat.

### 4.2 Kelas target
1. `NO_INTERNET`
2. `INTERNET_LAMBAT`
3. `KONEKSI_TIDAK_STABIL`
4. `GANGGUAN_PERANGKAT`

`LAINNYA` bukan kelas Random Forest di tahap ini. Ia adalah jalur pelaporan alternatif. Ia baru bisa dipertimbangkan sebagai kelas setelah kualitas dan jumlah labelnya tervalidasi di Tahap 2.

### 4.3 Prinsip anti-leakage (wajib)
Fitur HANYA dari informasi yang tersedia saat pelanggan membuat laporan.

**Dilarang sebagai fitur:**
- Hasil pemeriksaan teknisi
- Penyebab final gangguan
- Status penyelesaian / tindakan setelah laporan dibuat
- NIK, nomor pelanggan, nomor telepon, alamat, serial number
- Nilai ONU Rx, status link, ODP, ODC — kecuali terbukti tersedia saat laporan dibuat dan tervalidasi di audit (saat ini: jangan dipakai, jangan dikarang)

### 4.4 Rancangan evaluasi (Tahap 5, bukan sekarang)
- Pembagian train / test yang tepat, preprocessing di-fit hanya di data training (pipeline scikit-learn, tanpa kebocoran dari data test).
- Metrik: Confusion Matrix, Accuracy, Precision, Recall, F1-score (per kelas dan rata-rata).
- Tidak ada nilai metrik yang ditulis di Tahap 1. Nilai baru ada setelah training di Tahap 4–5.

### 4.5 Panduan awal per kategori (rancangan, isi final mengikuti audit)
| Kategori | Panduan awal yang akan diberikan |
|---|---|
| NO_INTERNET | Cek lampu ONT/router, cek kabel power dan kabel optik tidak tertekuk, restart ONT, cek apakah semua perangkat terdampak |
| INTERNET_LAMBAT | Cek jumlah perangkat terhubung, tutup aplikasi berat / streaming di perangkat lain, restart router, uji di satu perangkat dekat router |
| KONEKSI_TIDAK_STABIL | Catat kapan putus (saat hujan / jam tertentu / aktivitas tertentu), cek kabel longgar, restart ONT, uji dengan kabel LAN jika bisa |
| GANGGUAN_PERANGKAT | Cek satu perangkat vs semua perangkat, restart perangkat yang bermasalah, lupa jaringan lalu sambung ulang, cek apakah perangkat lain normal |

Panduan di atas adalah pemeriksaan dasar. Bukan diagnosis final.

---

## 5. Rekomendasi Struktur Folder

```
indicare/
├── README.md
├── docs/
│   ├── TAHAP-1-analisis-kebutuhan-dan-arsitektur.md   # file ini
│   ├── TAHAP-2-audit-dataset.md                        # Tahap 2 (nanti)
│   └── ... (satu file per tahap)
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI app, startup, load model
│   │   ├── core/
│   │   │   ├── config.py            # env, DB, model path
│   │   │   └── security.py          # auth (Tahap 8)
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── chat.py          # POST /chat
│   │   │       ├── reports.py       # laporan & tiket
│   │   │       └── health.py        # health check
│   │   ├── chatbot/
│   │   │   ├── conversation_manager.py
│   │   │   ├── input_validation.py
│   │   │   ├── feature_extraction.py
│   │   │   └── response_generator.py
│   │   ├── ml/
│   │   │   ├── model_loader.py      # load .pkl, predict
│   │   │   └── schemas.py           # input/output model
│   │   └── db/
│   │       ├── models.py            # tabel MySQL (SQLAlchemy)
│   │       └── session.py
│   └── tests/
│       ├── test_chat_flow.py
│       ├── test_feature_extraction.py
│       └── test_api.py
├── ml/
│   ├── data/
│   │   ├── raw/                     # MASTER DATA asli, JANGAN diedit
│   │   └── processed/               # hasil cleaning (Tahap 3)
│   ├── notebooks/
│   │   ├── 02-audit-dataset.ipynb
│   │   ├── 03-feature-engineering.ipynb
│   │   └── 04-training-random-forest.ipynb
│   ├── models/
│   │   └── random_forest_v1.pkl     # hasil Tahap 5
│   ├── train.py
│   ├── evaluate.py
│   └── preprocessing.py
└── mobile/
    └── lib/                         # Flutter, integrasi API (Tahap 10)
        ├── services/api_service.dart
        └── screens/chat_screen.dart
```

Alasan pemisahan: chatbot tidak tahu cara training model, model tidak tahu cara chat, API tidak tahu isi percakapan. Kalau satu bagian berubah, bagian lain tidak ikut rusak.

---

## 6. Daftar Kebutuhan Dataset dan Fitur

### 6.1 Dataset yang dibutuhkan (Tahap 2)
- File: **MASTER DATA 2026** (file aslinya, bukan ringkasan).
- Kunci waktu: **REPORTED DATE** — gunakan ini sebagai tanggal laporan.
- Cakupan: hanya keluhan pelanggan.
- **Keluarkan:** tiket pemeliharaan preventif dan tiket teknisi yang bukan keluhan pelanggan.
- Periksa: duplikasi, missing values, konsistensi gejala, validitas label.

Dokumen yang perlu dilampirkan untuk Tahap 2:
1. File MASTER DATA 2026 (CSV / Excel).
2. Laporan capstone (untuk menyamakan definisi kelas dan ruang lingkup).
3. Kamus kolom / data dictionary, jika ada — nama kolom, arti tiap kolom, contoh isi.

Tanpa file di atas, Tahap 2 tidak bisa menghasilkan angka audit yang valid.

### 6.2 Kandidat fitur — HANYA dari info saat laporan dibuat
Daftar ini kandidat awal. Daftar final ditetapkan setelah audit Tahap 2.

Kandidat yang wajar ditanyakan / diambil dari laporan:
- Apakah internet bisa dipakai sama sekali? (ya / tidak / sebagian)
- Apakah lambat? (ya / tidak)
- Apakah sering putus? (ya / tidak / kadang)
- Apakah semua perangkat terdampak? (semua / satu perangkat / sebagian)
- Jumlah perangkat terhubung (angka)
- Aktivitas saat gangguan (streaming / game / browsing / semua aktivitas / tidak tentu)
- Waktu / pola gangguan (terus-menerus / jam tertentu / saat hujan / tidak tentu) — hanya jika pelanggan menyebutkannya
- Gejala perangkat (lampu ONT mati / berkedip / normal / tidak tahu) — hanya jika pelanggan menyebutkannya

### 6.3 Yang TIDAK boleh jadi fitur
Lihat Bagian 4.3. Ringkasnya: hasil teknisi, penyebab final, status penyelesaian, data pribadi, serial number, dan nilai teknis yang dikarang.

### 6.4 Checklist audit Tahap 2 (akan dikerjakan setelah file diterima)
- [ ] Jumlah baris awal vs setelah filter keluhan pelanggan
- [ ] Jumlah duplikat dan cara penanganannya
- [ ] Missing values per kolom penting
- [ ] Distribusi 4 kelas + LAINNYA (jumlah, bukan tebakan)
- [ ] Konsistensi gejala vs label
- [ ] Apakah ada kolom yang bocor (leakage) dan harus dibuang
- [ ] Daftar fitur final yang disetujui

---

## 7. Risiko Teknis serta Cara Mengatasinya

| # | Risiko | Dampak | Mitigasi |
|---|---|---|---|
| R1 | Dataset tidak tersedia / tidak lengkap | Tahap 2–5 tertunda | Buat pipeline siap menerima file asli; jangan mengarang data training. Tahap 1 tetap bisa selesai tanpa data. |
| R2 | Label tidak konsisten / jumlah kelas timpang | Model bias ke kelas mayoritas | Audit label di Tahap 2, laporkan distribusi, pertimbangkan stratifikasi dan metrik per kelas di Tahap 5. Jangan menutup-nutupi ketidakseimbangan. |
| R3 | Data leakage (fitur dari hasil teknisi) | Akurasi palsu, model tidak berguna di dunia nyata | Daftar larangan di Bagian 4.3, review fitur di Tahap 3 sebelum training. |
| R4 | Bahasa pelanggan sangat bervariasi (singkatan, typo, bahasa daerah) | Feature extraction salah | Mulai dengan aturan + kamus gejala, uji dengan contoh percakapan nyata di Tahap 9, tambah variasi secara bertahap. |
| R5 | Chatbot menanyakan hal yang tidak relevan | Pelanggan frustrasi, berhenti di tengah | Pertanyaan mengikuti keluhan awal dan informasi yang belum ada (Bagian 3). Uji alur di Tahap 9. |
| R6 | Model terlalu percaya diri padahal input minim | Panduan salah arah | Tampilkan probabilitas, minta informasi tambahan jika keyakinan rendah, selalu sertakan batasan prediksi. |
| R7 | LLM dipakai sebagai pengganti Random Forest | Melanggar ruang lingkup penelitian | Pisahkan peran: LLM / aturan hanya untuk bahasa, Random Forest tetap satu-satunya pengklasifikasi. Dokumentasikan di laporan. |
| R8 | Integrasi Flutter–FastAPI bermasalah | Aplikasi mobile tidak bisa chat | Kontrak API ditulis dulu di Tahap 8 (request/response JSON), diuji dengan Postman / test otomatis sebelum integrasi Flutter di Tahap 10. |
| R9 | Kategori LAINNYA dipaksakan jadi kelas | Model belajar dari label yang belum tervalidasi | LAINNYA tetap jalur alternatif sampai Tahap 2 memvalidasi kualitas dan jumlah labelnya. |

---

## Hasil Tahap 1 — File yang dibuat

- `docs/TAHAP-1-analisis-kebutuhan-dan-arsitektur.md` — file ini
- Struktur folder `indicare/` sudah dibuat (backend / chatbot / ml / mobile / docs), masih kosong kecuali dokumen ini — kode dan model baru dibuat di tahapnya masing-masing.

## Cara menjalankan (Tahap 1)

Tahap 1 tidak ada kode yang dijalankan. Ini tahap analisis dan rancangan.
Yang bisa dicek sekarang:
1. Baca file ini, periksa apakah kebutuhan, arsitektur, dan alur percakapan sudah sesuai judul dan laporan capstone.
2. Siapkan file untuk Tahap 2: MASTER DATA 2026 dan laporan capstone.

## Hasil pengujian (Tahap 1)

Tidak ada pengujian model di tahap ini — dan memang tidak boleh ada nilai accuracy / F1 yang diklaim sebelum training.
Pengujian Tahap 1 adalah review: apakah 13 kebutuhan fungsional, arsitektur, dan daftar fitur sudah lengkap dan konsisten dengan batasan sistem.

## Persetujuan untuk lanjut

Tahap 2 (Audit dataset) baru dimulai setelah Tahap 1 ini disetujui.
Untuk Tahap 2, saya butuh file MASTER DATA 2026 dan laporan capstone dilampirkan di chat ini.
