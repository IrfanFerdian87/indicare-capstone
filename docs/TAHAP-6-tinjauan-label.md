# Tahap 6 — Tinjauan Pemetaan Label + Tuning Lanjutan

**Tanggal:** 2026-12-10
**Status:** selesai — KEPUTUSAN: pemetaan label TIDAK diubah, model v2 tetap dipakai
**Disetujui IRFAN:** 2026-12-10 ("sekalian aja")
**Script:** `ml/notebooks/06-label-review-dan-tuning-v2.py`
**Output mentah:** `docs/tahap6-output.txt`
**Dataset:** tidak berubah (2.265 baris, sama seperti Tahap 5)
**Model:** tidak berubah (`random_forest_v2.pkl`)

---

## 1. Latar belakang

Tahap 5 menyisakan dua keluhan yang masih salah: "internet mati
total" → GANGGUAN 0,36 dan "lampu LOS di modem merah" →
NO_INTERNET 0,94. Hipotesis awal: pemetaan label SYMPTOM → kelas
di Tahap 3 yang salah. Tahap 6 menguji hipotesis itu BERBASIS DATA,
bukan asumsi. Hasilnya: hipotesis DITOLAK untuk kedua kasus — dan
alasannya penting untuk sidang.

Aturan yang dijaga: label HANYA dari SYMPTOM, fitur HANYA dari
SUMMARY. Melabel dari SUMMARY itu sirkular (model menghafal aturan
yang kita buat sendiri) dan evaluasinya palsu.

---

## 2. Temuan 1 — "pergantian ont" tidak bisa dipulihkan jadi GANGGUAN

Gagasan: 836 baris SYMPTOM "PERGANTIAN ONT HVC" yang dibuang di
Tahap 3 (LAINNYA_EXCLUDE) dipulihkan sebagai GANGGUAN_PERANGKAT,
supaya model punya sinyal untuk permintaan ganti modem.

Fakta dari data:

- Ke-836 baris punya SYMPTOM yang IDENTIK: `null | NON TECHNICAL |
  PERGANTIAN ONT HVC`. Tidak ada pembeda di SYMPTOM.
- Isi SUMMARY-nya campuran: 181 baris menyebut rusak/obsolete/mati
  (kerusakan beneran), 256 baris menyebut loyalty/premium/hvc
  (upgrade loyalitas, bukan gangguan), 8 baris keduanya, **407 baris
  tidak keduanya** — mayoritas teks admin/pengukuran teknisi
  ("wajib diisi msisdn...", "moban rekan pergantian ont no..."),
  bukan keluhan pelanggan sama sekali.

Kesimpulan: memasukkan ke-836 baris utuh sebagai GANGGUAN berarti
memasukkan 31% upgrade loyalitas + 49% teks admin ke dalam kelas
"gangguan perangkat" — kelasnya jadi tercemar dan artinya berubah.
Memisahkan yang rusak dari yang loyalitas hanya bisa dari SUMMARY,
dan itu sirkular (dilarang). **Keputusan Tahap 3 DIPERTAHANKAN:
tetap exclude.** Ini bukan kegagalan — ini tinjauan yang membuktikan
keputusan lama sudah benar.

---

## 3. Temuan 2 — LOS tidak bisa dilabel ulang

Gagasan: baris ber-LOS dilabel jadi GANGGUAN_PERANGKAT, supaya
"lampu LOS merah" ketebak perangkat.

Fakta dari data:

- SYMPTOM yang mengandung kata "los": **0 baris. NOL.** Sinyal LOS
  hanya ada di SUMMARY (918 baris ber-`f_los=1`), dan 908 di
  antaranya berlabel NO_INTERNET (karena SYMPTOM-nya "mati total").
- Melabel dari SUMMARY = sirkular, dilarang (lihat §1).

Kesimpulan: **LOS tetap NO_INTERNET.** Dan ini bisa dipertahankan
di sidang: keempat kelas ini adalah kelas LEVEL GEJALA, bukan
akar masalah. Lampu LOS merah = internet mati total dari sisi
pengguna — dan panduan NO_INTERNET sudah mencakup "cek lampu di
ONT/router". Yang perlu diakui jujur: keyakinan 0,94 untuk kasus
ini terlalu tinggi (model terlalu pede pada kasus ambigu) — itu
soal kalibrasi, bukan soal label.

---

## 4. Temuan 3 — "internet mati total" bukan salah label

Pola fitur "hanya `f_no_internet=1`, sisanya 0" cuma ada di **19
baris** data latih+tes (14 NO_INTERNET, 2 LAMBAT, 2 GANGGUAN,
1 KONEKSI). Prediksi GANGGUAN 0,36 itu hampir seri (near-tie),
bukan bukti label salah. Dan sistem sudah menangani dengan benar:
keyakinan 0,36 < 0,50 → `needs_follow_up: true`, bot bertanya
lanjut alih-alih memaksakan jawaban. Ini desain Tahap 1 yang
bekerja sebagaimana mestinya.

---

## 5. Tuning lanjutan: tidak ada yang lebih baik (plateau)

Grid lebih lebar di fitur v2 yang sama (24 kombinasi:
`max_depth` [None, 12], `min_samples_leaf` [1, 2, 4],
`max_features` ['sqrt', None], `class_weight`
['balanced_subsample', 'balanced'], 5-fold CV, skor macro F1):

- Setting terbaik: **IDENTIK dengan v2 Tahap 5**
  (`balanced_subsample, max_depth=None, max_features='sqrt',
  min_samples_leaf=2, n_estimators=300`).
- CV macro F1: **0,522** (sama persis).
- Test: akurasi 0,6667, macro F1 0,4892, weighted F1 0,7134
  (sama persis). Confusion matrix sama persis.
- Uji 9 keluhan natural: **7/9** (sama persis).

Kesimpulan: v2 sudah mencapai plateau untuk fitur ini — tuning
lebih jauh tidak membantu. File kandidat `random_forest_v2_tuned.pkl`
dihapus karena isinya sama dengan v2; tidak ada model v3.
Bottleneck-nya data (2.265 baris, kelas minor kecil, teks tiket
vs keluhan natural), bukan setting model.

---

## 6. Keputusan akhir Tahap 6

1. **Pemetaan label TIDAK diubah.** Bukti §2–§4.
2. **Model TIDAK diganti.** v2 tetap model produksi; tuning
   lanjutan tidak menemukan yang lebih baik (§5).
3. **Tidak ada paket backend baru.** Paket zip Tahap 5
   (`indicare-backend-windows.zip`, 2026-12-10 14:17) tetap yang
   berlaku — IRFAN cukup install itu.
4. **Saran ke depan (butuh persetujuan, bukan Tahap 6):**
   kumpulkan keluhan natural pelanggan sebagai data latih tambahan
   (menutup kesenjangan teks tiket vs keluhan nyata — temuan
   train/serve skew Tahap 5), dan/atau tinjau definisi kelas
   bersama dosen (apakah "permintaan ganti ONT" layak jadi kelas
   sendiri atau masuk GANGGUAN_PERANGKAT dengan definisi yang
   diperbarui). Keduanya mengubah dataset dan hasil Tahap 4/5,
   jadi tidak dikerjakan diam-diam.

## 7. Nilai Tahap 6 untuk sidang

Tahap yang menyimpulkan "tidak diubah" tetap berharga: menunjukkan
bahwa setiap keputusan diuji dengan data, bukan asumsi. Tiga hal
yang bisa dijawab ke dosen dari tahap ini:

- "Kenapa pergantian ONT tidak dimasukkan sebagai gangguan?"
  → Karena 836 barisnya campuran (31% loyalty, 49% teks admin)
  dengan SYMPTOM identik — tidak bisa dipisah tanpa sirkular.
- "Kenapa LOS masuk NO_INTERNET, bukan perangkat?"
  → Karena kelas ini level gejala (LOS = internet mati), sinyal LOS
  tidak ada di SYMPTOM, dan melabel dari SUMMARY itu sirkular.
- "Kenapa tidak tuning lagi?"
  → Sudah dicoba grid lebih lebar (24 kombinasi); hasilnya identik
  — model sudah plateau, bottleneck-nya data.
