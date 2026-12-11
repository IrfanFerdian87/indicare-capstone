# INDICARE — TAHAP 3: Feature Engineering dan Preprocessing

Tanggal: 2026-12-02
Status: **Selesai — menunggu persetujuan untuk Tahap 4 (Training Random Forest)**

Asumsi yang dipakai (user bilang "oke" setelah Tahap 2):
1. v1 dibatasi SERVICE TYPE = INTERNET saja — dipakai.
2. Pemetaan SYMPTOM -> 4 kelas Tahap 2 disetujui — dipakai apa adanya.
3. UNMAPPED 173 baris dibuang untuk v1 — dipakai. Daftar agregatnya disimpan di `docs/unmapped-symptom-counts.csv` (46 gejala berbeda, tanpa baris PII), bisa direview manual nanti.
4. Ketidakseimbangan kelas ditangani dengan stratified split + metrik per kelas — disiapkan di sini, training-nya Tahap 4.

---

## 1. Keputusan desain terpenting (anti-sirkular)

Label berasal dari **SYMPTOM**. Kalau fitur juga diambil dari SYMPTOM,
model hanya menghafal aturan pemetaan label — evaluasinya palsu.

Karena itu di Tahap 3:
- **Label: dari SYMPTOM saja** (aturan Tahap 2).
- **Fitur teks: dari SUMMARY saja** (teks keluhan pelanggan).
- SYMPTOM tidak pernah dipakai sebagai fitur.

Ini keputusan yang sengaja dibuat dan harus ditulis di laporan capstone.
Konsekuensinya terlihat di Bagian 4: sinyal di SUMMARY lebih lemah daripada
di SYMPTOM — itu temuan jujur, bukan kegagalan preprocessing.

## 2. Normalisasi teks

Fungsi: `ml/preprocessing.py::normalize_text`
- Lowercase, hapus awalan `null |`, rapikan spasi berlebih.
- Normalisasi ejaan kategorikal: `NON TECHNICAL` / `NONTECHNICAL` -> `NON_TECHNICAL`,
  `Fiber` / `FIBER` -> `FIBER`, `Copper` / `COPPER` -> `COPPER`.
  Bug awal (Fiber vs FIBER terpisah) ditemukan saat audit Tahap 3 dan sudah diperbaiki.

## 3. Label

Aturan: `ml/preprocessing.py::map_symptom_to_label`, prioritas
NO_INTERNET > INTERNET_LAMBAT > KONEKSI_TIDAK_STABIL > GANGGUAN_PERANGKAT,
lalu LAINNYA_EXCLUDE, lalu UNMAPPED_REVIEW.

Hasil pada CUSTOMER 2026 + INTERNET (n=3.456):
| Label | Jumlah |
|---|---|
| NO_INTERNET | 1.762 |
| INTERNET_LAMBAT | 294 |
| GANGGUAN_PERANGKAT | 132 |
| KONEKSI_TIDAK_STABIL | 77 |
| LAINNYA_EXCLUDE (dibuang) | 1.018 |
| UNMAPPED_REVIEW (dibuang untuk v1) | 173 |
| **Usable v1** | **2.265** |

## 4. Fitur v1 (11 kolom)

File: `ml/data/processed/indicare_v1_features.csv` — 2.265 baris, 13 kolom
(incident_id + reported_month + 3 kategorikal + label + 7 fitur keyword).

### 4.1 Fitur keyword dari SUMMARY (biner 0/1)
| Fitur | Aturan (regex, lowercase) |
|---|---|
| f_no_internet | mati total \| tidak bisa \| tidak ada internet \| no internet \| mati |
| f_slow | lambat \| lemot \| loading |
| f_unstable | putus \| intermitten \| kadang |
| f_device | modem \| ont \| router \| stb \| perangkat |
| f_los | kata `los` (word boundary) |
| f_cable_physical | kabel \| odp \| odc \| fisik |
| f_voice_issue | telepon \| nada \| voice |

### 4.2 Fitur kategorikal / waktu
- `customer_segment`: PL-TSEL 2.026 (89,5%), RBS 205, DPS 22, DSS 10, DGS 2.
- `technology`: FIBER 2.192 (96,8%), COPPER 68, UNKNOWN 4, NON_FIBER 1.
- `classification_flag`: TECHNICAL 2.256 (99,6%), NON_NUMBERING 6, UNKNOWN 2, BILLING 1.
- `reported_month`: Jun 586, Jul 738, Agu 386, Sep 483, Okt 72. Jan–Mei = 0 di subset INTERNET usable.

### 4.3 Seberapa kuat tiap fitur? (rata-rata per label)

| Label | f_no_internet | f_slow | f_unstable | f_device | f_los | f_cable | f_voice |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO_INTERNET (1.762) | 0,048 | 0,002 | 0,056 | 0,779 | **0,515** | **0,377** | 0,005 |
| INTERNET_LAMBAT (294) | 0,105 | **0,446** | 0,109 | 0,888 | 0,017 | 0,078 | 0,014 |
| KONEKSI_TIDAK_STABIL (77) | 0,078 | 0,169 | **0,506** | 0,870 | 0,013 | 0,052 | 0,000 |
| GANGGUAN_PERANGKAT (132) | 0,098 | 0,053 | 0,068 | 0,735 | 0,030 | 0,091 | 0,015 |
| Rata-rata semua | 0,059 | 0,068 | 0,079 | 0,794 | 0,405 | 0,311 | 0,006 |

Yang bisa dibaca dari tabel ini:
- **Bagus:** f_slow membedakan LAMBAT (0,446 vs 0,002–0,169), f_unstable membedakan
  TIDAK_STABIL (0,506 vs 0,056–0,109), f_los + f_cable membedakan NO_INTERNET
  (los 0,515 vs 0,013–0,030; kabel 0,377 vs 0,052–0,091).
- **Lemah:** f_no_internet hanya 0,048–0,105 di semua kelas — SUMMARY jarang
  menulis "mati total" walau SYMPTOM-nya begitu. f_device 0,73–0,89 di semua
  kelas — hampir semua SUMMARY menyebut ONT/modem, jadi tidak membedakan.
  f_voice_issue 0,006 — praktis nol di subset INTERNET.
- **267 baris (11,8%) punya semua fitur teks = 0.** Baris-baris itu hanya bisa
  diklasifikasi dari fitur kategorikal — yang juga hampir konstan (lihat 4.2).
  Ini batas nyata dataset v1, bukan kesalahan kode.

### 4.4 Fitur yang direkomendasikan DIPAKAI / DIBUANG saat training (Tahap 4)
- **Dipakai:** f_slow, f_unstable, f_los, f_cable_physical, f_no_internet.
- **Dipakai dengan catatan:** f_device, f_voice_issue — sinyalnya lemah, tapi
  disimpan di file agar Tahap 4 bisa menguji pengaruhnya (feature ablation).
- **Direkomendasikan dibuang saat training:** classification_flag (99,6% satu nilai),
  technology (96,8% FIBER), customer_segment (89,5% PL-TSEL), reported_month
  (hanya Jun–Okt, berisiko model belajar bulan, bukan gejala).
  Keputusan finalnya di Tahap 4, setelah uji ablation — file processed tetap
  menyimpan kolom-kolom itu untuk audit.

## 5. Missing values — penanganan

- SUMMARY: 0% kosong di subset usable (sudah dicek Tahap 2).
- TECHNOLOGY kosong: 4 baris -> `UNKNOWN`.
- CUSTOMER SEGMENT kosong: 0 baris di subset usable (5 baris kosong ada di
  CUSTOMER 2026 semua service, tapi tidak masuk subset INTERNET usable).
- CLASSIFICATION FLAG kosong: 2 baris -> `UNKNOWN`.
- Tidak ada imputasi angka, karena tidak ada fitur numerik kontinu di v1.
- Tidak ada baris yang dibuang karena missing di Tahap 3 — pembuangan hanya
  dari filter Tahap 2 (LAINNYA + UNMAPPED).

## 6. Yang TIDAK dibuat di Tahap 3

- Tidak ada fitur jumlah perangkat, aktivitas saat gangguan, atau cakupan
  perangkat — kolomnya tidak ada di data historis (temuan Tahap 2).
  Fitur-fitur itu TIDAK dikarang.
- Tidak ada resampling / oversampling / SMOTE di Tahap 3.
  Ketidakseimbangan ditangani di Tahap 4 dengan stratified split dan
  metrik per kelas.
- Tidak ada training model di Tahap 3. File `.pkl` belum ada — itu Tahap 4–5.
- Tidak ada kolom leakage atau PII di file processed. Kolom yang disimpan
  hanya: incident_id, reported_month, customer_segment, technology,
  classification_flag, label, dan 7 fitur keyword.

## 7. File yang dibuat

- `ml/preprocessing.py` — fungsi normalisasi, mapping label, ekstraksi fitur.
- `ml/notebooks/03-feature-engineering.py` — runner yang membangun dataset processed.
- `ml/data/processed/indicare_v1_features.csv` — 2.265 baris, dataset siap training.
- `docs/unmapped-symptom-counts.csv` — 46 gejala UNMAPPED (agregat, tanpa PII).
- `docs/tahap3-output.txt` — output mentah runner.
- `docs/TAHAP-3-feature-engineering-dan-preprocessing.md` — file ini.

## 8. Cara menjalankan ulang

```bash
python3 ml/notebooks/03-feature-engineering.py
# output: ml/data/processed/indicare_v1_features.csv (2.265 baris)
```

Prasyarat: salinan bersih `/tmp/indicare-audit/master-clean.xlsx`
(lihat Tahap 2 — file asli gagal dibaca openpyxl karena bug autoFilter).

## 9. Persetujuan untuk lanjut

Tahap 4 (Training Random Forest) baru dimulai setelah Tahap 3 ini disetujui.
Yang perlu disetujui:
1. Desain anti-sirkular di Bagian 1 (fitur dari SUMMARY, label dari SYMPTOM)?
2. Daftar fitur di Bagian 4, termasuk rekomendasi buang classification_flag /
   technology / customer_segment / reported_month saat training?
3. Dataset processed 2.265 baris sudah benar sebagai data training v1?

Catatan jujur untuk laporan: karena sinyal SUMMARY lemah (267 baris tanpa
keyword sama sekali, f_device hampir konstan), ekspektasi Tahap 4 harus
realistis — model v1 kemungkinan kuat di LAMBAT dan TIDAK_STABIL,
lemah di GANGGUAN_PERANGKAT, dan NO_INTERNET banyak bergantung pada
f_los + f_cable. Itu akan dibuktikan dengan confusion matrix di Tahap 5,
bukan diklaim di sini.
