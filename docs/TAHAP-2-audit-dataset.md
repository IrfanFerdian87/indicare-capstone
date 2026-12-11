# INDICARE — TAHAP 2: Audit Dataset dan Analisis Kualitas Data

Judul: "Integrasi Model Machine Learning Berbasis Random Forest pada Aplikasi Mobile untuk Klasifikasi dan Penanganan Gangguan IndiHome."
Tanggal: 2026-12-02
Status: **Selesai — menunggu persetujuan untuk Tahap 3**

Sumber yang diaudit:
- Laporan: `LAPORAN_CAPSTONE_PROJECT_FIX.docx` — Irfan Ferdiansyah, NIM 41523110066, Universitas Mercu Buana, 2026. Laporan ini berisi BAB I–III saja. Hasil implementasi dan pengujian aktual belum dinyatakan di laporan — konsisten dengan itu, laporan ini juga tidak mengklaim nilai accuracy / precision / recall / F1.
- Dataset: `MASTER_DATA_0_sh3m.xlsx`, sheet `REKAP HARIAN NEW`.

Skrip audit: `ml/notebooks/02-audit-dataset.py` dan `ml/notebooks/02-audit-filtered.py`.
Output mentah (agregat, tanpa nilai PII): `docs/audit-output.txt`, `docs/audit-filtered.txt`.

> Privasi: audit ini hanya menampilkan hitungan agregat. Tidak ada nama pelanggan,
> nomor telepon, alamat, NIK, nomor pelanggan, atau serial number yang ditampilkan.

---

## 1. Ringkasan eksekutif

| Ukuran | Jumlah |
|---|---|
| Baris total di file (termasuk header dihitung terpisah) | 20.650 baris data, 165 kolom (pandas) |
| Baris dengan INCIDENT terisi | 9.368 |
| Baris kosong / filler | 11.282 (54,6%) |
| REPORTED DATE ter-parse | 9.367 |
| REPORTED DATE tahun 2026 | 9.017 |
| Setelah filter: 2026 + SOURCE TICKET = CUSTOMER | **5.185** |
| Setelah filter: CUSTOMER 2026 + SERVICE TYPE = INTERNET | **3.456** |
| Usable 4 kelas (mapping usulan, INTERNET only) | **2.265** |

**Temuan terpenting:**
1. File bukan 20.650 keluhan. Lebih dari separuhnya baris kosong.
2. Tidak ada kolom label untuk 4 kelas. Label harus dibuat dari pemetaan SYMPTOM — dan pemetaan itu harus divalidasi, bukan dianggap sudah benar.
3. Setelah filter yang sesuai brief, kelas sangat timpang: NO_INTERNET mendominasi, KONEKSI_TIDAK_STABIL hanya 77 baris (INTERNET only).
4. Fitur yang direncanakan di Tahap 1 — jumlah perangkat terhubung, aktivitas saat gangguan, apakah semua perangkat terdampak — **tidak ada di dataset ini**. Model v1 tidak bisa dilatih dari fitur-fitur itu.
5. Banyak kolom leakage dan PII yang memang ada di file, dan semuanya harus dibuang sebagai fitur.

---

## 2. Struktur file

- 1 sheet: `REKAP HARIAN NEW`.
- 20.650 baris data, 165 kolom menurut pandas. Openpyxl melaporkan max_row 20.651 dan max_col 166 karena ada kolom-kolom kosong di ujung.
- Sekitar 60 kolom 100% kosong (misalnya SUBSIDIARY, HIERARCHY PATH, NOTES ESKALASI, QC NPS) dan banyak kolom `Unnamed: ...` tanpa header. Semua itu harus dibuang di Tahap 3.

### Catatan teknis pembacaan file
File asli gagal dibaca penuh oleh openpyxl/pandas dengan error:
`ValueError: Value must be either numerical or a string containing a wildcard`
pada parsing autoFilter worksheet. Ini bug filter di file, bukan isi data yang rusak.
Solusi yang dipakai: membuat salinan bersih di `/tmp/indicare-audit/master-clean.xlsx`
dengan menghapus elemen `<autoFilter>` dan `calcChain.xml` saja — nilai sel tidak
diubah. Salinan itu yang dipakai audit. File asli di `workspace/user/files/` tidak diubah.

---

## 3. Baris kosong dan duplikasi

| Pemeriksaan | Hasil |
|---|---|
| Baris total | 20.650 |
| INCIDENT kosong | 11.282 (54,6%) |
| INCIDENT terisi, unik | 9.368, duplikat ekstra 0 |
| Duplikat baris penuh | 11.281 — hampir semuanya baris kosong yang berulang |
| SERVICE NO duplikat ekstra | 1.383 (pelanggan yang lapor berulang — wajar, bukan duplikat baris) |
| CUSTOMER ID duplikat ekstra | 1.578 (alasan sama) |
| TICKET ID GAMAS | hanya 429 terisi, 36 nilai unik — bukan kunci utama |

Keputusan: **buang 11.282 baris kosong**. Unit analisis adalah baris dengan INCIDENT terisi (9.368).

---

## 4. REPORTED DATE

- Ter-parse: 9.367 dari 9.368 baris ber-INCIDENT.
- Rentang: 12 Agustus 2024 – 8 Oktober 2026.
- Per tahun: 2024 = 1, 2025 = 349, **2026 = 9.017**.
- Per bulan 2026 (semua sumber): Jan 15, Feb 17, Mar 6, Apr 21, Mei 29, **Jun 2.598, Jul 2.716, Agu 1.723, Sep 1.540**, Okt 352.
- Per bulan 2026 (CUSTOMER saja): Jan 15, Feb 14, Mar 5, Apr 15, Mei 17, **Jun 1.037, Jul 1.298, Agu 1.371, Sep 1.143**, Okt 270.

Artinya: dataset ini **bukan satu tahun penuh 2026**. Konsentrasinya Juni–September 2026.
Itu harus ditulis di laporan sebagai keterbatasan, bukan disamarkan sebagai data setahun.

---

## 5. Filter sesuai brief: keluhan pelanggan saja

| SOURCE TICKET (tahun 2026, n=9.017) | Jumlah |
|---|---|
| CUSTOMER | 5.185 |
| PROACTIVE | 3.767 |
| GAMAS | 62 |
| Kosong | 3 |

Sesuai brief, **PROACTIVE (3.767) dan GAMAS (62) dikeluarkan** — itu bukan keluhan pelanggan.
Sisa yang dipakai audit lanjutan: **5.185 baris CUSTOMER 2026**.

Di dalam 5.185 itu:
- SERVICE TYPE: INTERNET 3.456, IPTV 673, VOICE 666, ASTINET 74, lainnya kecil, kosong 175.
- STATUS: CLOSED 4.923, KENDALA 246, BACKEND 7, PENDING 5, ANALYSIS 3, `cLOSED` 1 (inkonsistensi kapitalisasi — perlu normalisasi).
- CLASSIFICATION FLAG: TECHNICAL 3.668, NON TECHNICAL 1.201, NONTECHNICAL 210 (dua ejaan untuk hal yang sama — perlu normalisasi), BILLING 9, NON NUMBERING 9, kosong 88.
- WITEL: JAKPUS 5.085, JAKSEL 1, kosong 99. Praktis tidak ada variasi geografis — WITEL tidak bisa dipakai sebagai fitur pembeda.

---

## 6. SYMPTOM — sumber label terdekat, dan masalahnya

Tidak ada kolom label 4 kelas di file. Kolom terdekat adalah SYMPTOM (188 nilai unik)
dan CLASSIFICATION PATH (159 nilai unik, berupa kode seperti `A_INTERNET_001_001_002`).

SYMPTOM teratas di CUSTOMER 2026 (n=5.185):
| SYMPTOM | Jumlah |
|---|---|
| Tidak Bisa Browsing - 2P / 3P Mati Total | 2.022 |
| PERGANTIAN ONT HVC | 1.096 |
| Jaringan Tidak Layak - Fiber - Telepon mati / Tidak ada nada | 321 |
| Bisa Browsing - Lambat | 304 |
| Jaringan Tdk Bisa Diukur - Telepon mati / Tidak ada nada | 103 |
| Permintaan Cabut APS Telp/Internet/USeeTV | 87 |
| Keluhan/kendala Project Penggantian ONT Obsolete | 77 |
| Tidak Bisa Browsing - Tidak Bisa Koneksi | 67 |
| Jaringan Tidak Layak - Non Fiber - Telepon mati / Tidak ada nada | 66 |
| Bisa Browsing (FISIK) - Lambat | 59 |
| Bisa Browsing (FISIK) - Intermitten / Putus-Putus | 58 |
| Mati Total Fisik | 56 |
| Perangkat Pelanggan - Petugas Diminta Datang | 54 |
| modem rusak | 47 |

Masalah yang terlihat:
- Banyak SYMPTOM adalah **permintaan / proyek**, bukan gangguan: PERGANTIAN ONT HVC (1.096),
  migrasi paket, cabut layanan, upgrade, pindah alamat. Itu jalur LAINNYA / dikeluarkan.
- Banyak SYMPTOM adalah **voice / telepon mati**, bukan internet.
- Ejaan tidak konsisten: `NON TECHNICAL` vs `NONTECHNICAL`, `los` / `LOS` / `Los`,
  `reti` / `RETI`, `cLOSED` vs `CLOSED`, awalan `null |` di sebagian besar SYMPTOM.

---

## 7. Pemetaan usulan SYMPTOM -> 4 kelas (perlu divalidasi)

Aturan usulan yang dipakai untuk menghitung (prioritas: NO_INTERNET > LAMBAT > STABIL > PERANGKAT):

- **NO_INTERNET:** mengandung "mati total" atau "tidak bisa koneksi"
- **INTERNET_LAMBAT:** mengandung "lambat"
- **KONEKSI_TIDAK_STABIL:** mengandung "intermitten" atau "putus-putus"
- **GANGGUAN_PERANGKAT:** mengandung "modem rusak", "perangkat pelanggan", atau "ap mati"
- **LAINNYA / dikeluarkan:** mengandung "pergantian ont", "permintaan", "migrasi", "cabut", atau "project"
- **UNMAPPED:** sisanya, perlu review manual

### Hasil — CUSTOMER 2026 + SERVICE TYPE INTERNET (n=3.456)

| Kelas usulan | Jumlah | % |
|---|---|---|
| NO_INTERNET | 1.762 | 51,0% |
| INTERNET_LAMBAT | 294 | 8,5% |
| KONEKSI_TIDAK_STABIL | 77 | 2,2% |
| GANGGUAN_PERANGKAT | 132 | 3,8% |
| **Total usable 4 kelas** | **2.265** | **65,5%** |
| LAINNYA / dikeluarkan | 1.018 | 29,5% |
| UNMAPPED (perlu review) | 173 | 5,0% |

### Hasil — CUSTOMER 2026 semua SERVICE TYPE (n=5.185, untuk perbandingan)

| Kelas usulan | Jumlah |
|---|---|
| NO_INTERNET | 2.206 |
| INTERNET_LAMBAT | 365 |
| KONEKSI_TIDAK_STABIL | 92 |
| GANGGUAN_PERANGKAT | 220 |
| Total usable 4 kelas | 2.883 |
| LAINNYA / dikeluarkan | 1.373 |
| UNMAPPED | 929 |

UNMAPPED terbanyak di semua service type adalah gejala voice / TV
("Telepon mati / Tidak ada nada", "LiveTV tidak muncul") — alasan lain
untuk membatasi v1 ke INTERNET saja.

**Ini pemetaan usulan, bukan label final.** Aturan di atas sederhana dan bisa
salah di kasus batas, misalnya "Tidak Bisa Browsing" tanpa kata "mati total"
(8 baris di subset INTERNET) atau "Jaringan Tidak Layak" yang ambigu.
Keputusan validasi ada di tangan peneliti / pembimbing sebelum Tahap 3.

---

## 8. Missing values

Pada subset CUSTOMER 2026 (n=5.185) — kolom kunci:
| Kolom | Kosong | % |
|---|---|---|
| SYMPTOM | 15 | 0,3% |
| SUMMARY | 0 | 0,0% |
| KENDALA AWAL | 1.200 | 23,1% |
| SERVICE TYPE | 175 | 3,4% |
| CUSTOMER SEGMENT | 5 | 0,1% |
| TECHNOLOGY | 341 | 6,6% |
| ONU RX | 1.120 | 21,6% |
| REDAMAN | 1.700 | 32,8% |

Secara keseluruhan file, banyak kolom 55%+ kosong karena baris kosong,
dan banyak kolom 90–100% kosong (REPORTED PRIORITY 100%, SUBSIDIARY 100%,
HIERARCHY PATH 100%, CAUSE 100% terisi 1 nilai, RESOLUTION 100% terisi 1 nilai).
Kolom-kolom itu dibuang di Tahap 3.

KENDALA AWAL (2.254 nilai unik di seluruh file) sangat berantakan:
`PERGANTIAN ONT HVC` 1.005, `GANTI ONT` 102, `los` / `LOS` / `Los`,
`reti` / `RETI`, `ont hang` / `ONT HANG`, nama apartemen / gedung
(`SEASON CITY`, `MEDITERANIA`) — kolom ini tidak bisa langsung jadi fitur
tanpa normalisasi berat, dan sebagian isinya bukan gejala.

---

## 9. Kolom leakage — ada di file, wajib dibuang

Kolom-kolom ini ada di file dan **dilarang** jadi fitur prediksi awal:

CAUSE, RESOLUTION, SOLUTION, DESCRIPTION ACTUAL SOLUTION, TSC RESULT,
SCC RESULT, ONU RX, REDAMAN, PERBAIKAN, WORKLOG SUMMARY, LAST UPDATE WORKLOG,
RESOLVE DATE, STATUS DATE, STATUS, PENDING REASON, NOTES ESKALASI.

Alasan: semuanya baru diketahui setelah pemeriksaan teknisi / setelah laporan
dibuat, atau merupakan hasil pengukuran teknisi. Memakainya = data leakage,
akurasi akan palsu.

Catatan khusus:
- ONU RX dan REDAMAN memang terlihat seperti fitur teknis yang menarik,
  tetapi keduanya adalah hasil pengukuran, kosong 21,6% dan 32,8% di subset
  pelanggan, dan tidak tersedia saat pelanggan membuat laporan. **Dibuang.**
- TEMPLATE TICKET berisi teks tiket lengkap termasuk nama pelanggan, nomor
  telepon, dan hasil pengukuran (misalnya nilai ONU Rx di dalam teks).
  Kolom ini tidak dipakai sebagai fitur. Jika SUMMARY dipakai, harus
  dipastikan tidak ada nilai teknis / PII yang bocor lewat teks.

## 10. Kolom PII — ada di file, wajib dibuang

CUSTOMER NAME, CONTACT NAME, CONTACT PHONE, CONTACT EMAIL, CUSTOMER ID,
SERVICE ID, SERVICE NO, SN ONT, TIPE ONT, NIK, ALAMAT, CLID, EXTERNAL TICKET ID.

Semuanya dilarang jadi fitur. Audit ini tidak menampilkan nilainya.

---

## 11. Fitur yang direncanakan tapi TIDAK ADA di dataset

Dari Tahap 1, tiga fitur chatbot ini tidak ada kolomnya di MASTER DATA:

1. Jumlah perangkat yang terhubung — tidak ada kolomnya.
2. Aktivitas saat gangguan (streaming / game / browsing) — tidak ada kolomnya.
3. Apakah semua perangkat terdampak atau hanya satu — tidak ada kolomnya
   (hanya bisa ditebak kasar dari teks SUMMARY / SYMPTOM, tidak terstruktur).

Konsekuensi untuk Tahap 3–4:
- Model v1 hanya bisa dilatih dari yang ada: SYMPTOM / SUMMARY (teks),
  SERVICE TYPE, CUSTOMER SEGMENT, TECHNOLOGY, CLASSIFICATION FLAG
  (setelah normalisasi), dan mungkin bulan laporan.
- Tiga fitur di atas tetap bisa ditanyakan chatbot ke pelanggan baru,
  tetapi **tidak bisa jadi fitur training v1** karena tidak ada di data historis.
  Itu harus ditulis sebagai keterbatasan, dan datanya baru terkumpul
  secara prospektif setelah aplikasi berjalan.

---

## 12. Daftar fitur final kandidat (untuk disetujui di Tahap 3)

**Dipakai (kandidat):**
- `SYMPTOM` — teks, sumber utama label dan fitur (setelah pemetaan + normalisasi)
- `SUMMARY` — teks, fitur pendukung (keyword: lambat / putus / mati total / tidak bisa / los)
- `SERVICE TYPE` — kategorikal (v1 dibatasi INTERNET)
- `CUSTOMER SEGMENT` — kategorikal (dominan PL-TSEL)
- `TECHNOLOGY` — kategorikal
- `CLASSIFICATION FLAG` — kategorikal, setelah normalisasi ejaan
- Bulan REPORTED DATE — hanya sebagai konteks waktu, bukan fitur utama

**Dibuang:**
- Semua kolom di Bagian 9 (leakage) dan Bagian 10 (PII)
- ~60 kolom 100% kosong + kolom `Unnamed: ...`
- WITEL (praktis hanya JAKPUS), REGION (1 nilai)
- KENDALA AWAL — terlalu berantakan untuk v1, ditinjau ulang hanya jika diperlukan
- TEMPLATE TICKET / TEMPLATE TICKET.1 — teks tiket mentah, mengandung PII dan hasil pengukuran

**Belum diputuskan (butuh persetujuan):**
- Apakah v1 dibatasi ke SERVICE TYPE = INTERNET saja? (direkomendasikan: ya)
- Apakah pemetaan SYMPTOM di Bagian 7 disetujui, atau ada SYMPTOM yang harus dipindah kelas?
- Bagaimana menangani UNMAPPED 173 baris (INTERNET) — buang, atau review manual satu per satu?
- Bagaimana menangani ketidakseimbangan kelas (77 vs 1.762)? Opsi dibahas di Tahap 3–4: stratified split, metrik per kelas, dan pelaporan F1 per kelas — bukan menutup-nutupi dengan accuracy saja.

---

## 13. Risiko yang dikonfirmasi dari audit

| Risiko | Bukti dari data | Mitigasi |
|---|---|---|
| Kelas timpang parah | KONEKSI_TIDAK_STABIL 77 vs NO_INTERNET 1.762 | Stratified split, evaluasi per kelas, jangan hanya laporkan accuracy |
| Label tidak ada, harus dipetakan | Tidak ada kolom label 4 kelas | Pemetaan SYMPTOM di Bagian 7 + validasi manual sebelum training |
| Data bukan setahun penuh | Jun–Sep 2026 dominan, Jan–Mei sangat sedikit | Tulis keterbatasan periode di laporan |
| Banyak permintaan non-gangguan | PERGANTIAN ONT 1.096, migrasi, cabut | Keluarkan ke LAINNYA, jangan dipaksakan jadi kelas |
| Teks tidak konsisten | `los`/`LOS`, `NON TECHNICAL`/`NONTECHNICAL`, `cLOSED` | Normalisasi di Tahap 3 (lowercase, strip, kamus ejaan) |
| Fitur chatbot tidak ada di data historis | Jumlah perangkat, aktivitas, cakupan perangkat | Model v1 tanpa fitur itu; kumpulkan prospektif |

---

## Hasil Tahap 2 — file yang dibuat

- `docs/TAHAP-2-audit-dataset.md` — file ini
- `ml/notebooks/02-audit-dataset.py` — skrip audit utama
- `ml/notebooks/02-audit-filtered.py` — skrip audit subset + keyword
- `docs/audit-output.txt`, `docs/audit-filtered.txt` — output agregat skrip audit

## Cara menjalankan ulang audit

```bash
python3 ml/notebooks/02-audit-dataset.py
python3 ml/notebooks/02-audit-filtered.py
```

Catatan: file asli gagal dibaca openpyxl karena bug autoFilter.
Pakai salinan bersih `/tmp/indicare-audit/master-clean.xlsx`
(autoFilter + calcChain dihapus, nilai tidak diubah), atau perbaiki
salinan itu dari file asli dengan langkah yang sama sebelum menjalankan skrip.

## Persetujuan untuk lanjut

Tahap 3 (Feature engineering dan preprocessing) baru dimulai setelah Tahap 2 ini disetujui,
terutama 4 keputusan di Bagian 12:
1. v1 dibatasi INTERNET saja?
2. Pemetaan SYMPTOM -> 4 kelas disetujui?
3. UNMAPPED 173 baris dibuang atau direview manual?
4. Penanganan ketidakseimbangan kelas disepakati?
