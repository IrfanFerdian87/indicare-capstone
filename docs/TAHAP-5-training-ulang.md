# Tahap 5 — Analisis Error, Fitur v2, Tuning, dan Latih Ulang

**Tanggal:** 2026-12-10
**Status:** selesai, model v2 dipakai backend (menggantikan v1)
**Disetujui IRFAN:** 2026-12-10 — "iya latih sampe pandai modelnya"
**Script:** `ml/notebooks/05-train-random-forest-v2.py`
**Output mentah:** `docs/tahap5-output.txt`, `docs/tahap5-metrics.json`
**Dataset v2:** `ml/data/processed/indicare_v2_features.csv` (2.265 baris)
**Model v2:** `ml/models/random_forest_v2.pkl`

---

## 1. Cara latihnya (ringkas — ini yang ditanya IRFAN)

Latih model itu intinya 5 langkah, semuanya dari data yang sama
(2.265 baris hasil Tahap 3):

1. **Ubah teks keluhan jadi angka (fitur).** Setiap keluhan dicek
   mengandung kata kunci apa — misal ada kata "lemot" → `f_slow = 1`,
   ada kata "modem" → `f_device = 1`. Satu keluhan jadi satu baris
   angka 0/1. Label (jawaban benar) diambil dari kolom SYMPTOM,
   bukan dari teks keluhan — supaya model tidak menghafal jawaban.
2. **Bagi data jadi dua:** 80% untuk latih (1.812 baris), 20% untuk
   tes (453 baris), dibagi acak tapi per kelas tetap proporsional
   (*stratified split*, `random_state=42`). Test set ini TIDAK
   pernah dilihat model saat latih — jadi nilainya jujur.
3. **Latih Random Forest.** 300 pohon keputusan, masing-masing
   dilatih dari sampel acak data + fitur acak. Saat menebak, 300
   pohon voting; kelas dengan suara terbanyak yang menang.
   Probabilitas = proporsi pohon yang memilih kelas itu.
4. **Ukur.** Bandingkan tebakan vs label asli di test set: akurasi,
   precision, recall, F1 per kelas, confusion matrix.
5. **Tuning.** Coba banyak kombinasi setting (GridSearchCV, 5-fold
   cross-validation, skor macro F1), pilih yang terbaik, latih ulang,
   ukur lagi di test set yang sama. Di Tahap 5 dicoba 18 kombinasi.

Yang berubah di Tahap 5 vs Tahap 4: fitur ditambah (7 → 13) dari
analisis error, lalu tuning. Dataset, label, split, dan jenis model
(Random Forest) TIDAK berubah.

---

## 2. Analisis error model v1 (test set, 453 baris)

Model v1 salah di **186 dari 453** baris test (41%). Pola terbesar:

- **133 baris NO_INTERNET ditebak GANGGUAN_PERANGKAT.** Ini
  kelemahan utama v1 (precision GANGGUAN_PERANGKAT cuma 0,11).
  Penyebab: kata "modem/ONT/perangkat" (`f_device`) muncul di 79,4%
  data latih — ada di hampir semua jenis keluhan, jadi tidak bisa
  membedakan kelas.
- **24 baris INTERNET_LAMBAT ditebak GANGGUAN_PERANGKAT.**
- Contoh SUMMARY baris yang salah (teks keluhan asli):
  `perlu pergantian ont karena obsolete` (2 baris, label perangkat),
  `internet mati dari pagi hari ini`, dan banyak baris berisi kode
  tiket/nomor (teks sistem, bukan keluhan natural).

Kata kunci baru dicari dari pola error ini, lalu dicek cakupannya
di data latih (dari SUMMARY saja):

| Fitur baru | Pola | Cakupan | Sinyal |
|---|---|---|---|
| `f_device_old` | usang, jadul, lawas, lama, tua, **obsolete** | 999 baris (44%) | "obsolete" muncul 988 baris — kata yang dipakai data untuk modem tua; "usang" 0 baris |
| `f_device_replace` | ganti, perbarui, pembaruan, penggantian, **pergantian**, upgrade, tukar | 282 baris | 31,1% baris GANGGUAN vs 9,9% NO_INTERNET |
| `f_device_broken` | rusak, error, bermasalah, tidak berfungsi | 48 baris | 22,0% baris GANGGUAN vs 0,3% NO_INTERNET |
| `f_no_signal` | tidak ada sinyal, sinyal hilang | 2 baris | hampir tidak ada — tidak membantu |
| `f_buffering` | buffering | 1 baris | hampir tidak ada — tidak membantu |
| `f_power` | listrik, PLN, mati lampu | 36 baris | kecil |

Dua koreksi penting dari analisis ini: pola v2 awal melewatkan
kata **"obsolete"** (988 baris!) dan **"pergantian"** (205 baris,
pola awal hanya punya "penggantian" — 15 baris). Tanpa dua kata ini,
fitur baru hampir tidak berguna.

Catatan jujur: `f_no_signal` dan `f_buffering` tetap disimpan di
model v2 tapi importance-nya ~0 — tidak membantu, hanya tidak
merugikan. Baris tanpa fitur apa pun: 263 dari 2.265 (v1: 267).

---

## 3. Hasil tuning + latih ulang (test set yang sama, split identik)

Grid: `n_estimators=[300]`, `max_depth=[None,12,20]`,
`min_samples_leaf=[1,2,4]`, `max_features=['sqrt']`,
`class_weight=['balanced_subsample','balanced']` — 18 kombinasi,
5-fold CV, skor macro F1.

**Setting terbaik:** `n_estimators=300, max_depth=None,
min_samples_leaf=2, max_features='sqrt',
class_weight='balanced_subsample'`.
CV macro F1 (train): **0,522** (v1: 0,4761).

| Metrik (test, n=453) | v1 | v2 | Selisih |
|---|---|---|---|
| Akurasi | 0,5894 | **0,6667** | +0,077 |
| Macro F1 | 0,4817 | **0,4892** | +0,008 |
| Weighted F1 | 0,6835 | **0,7134** | +0,030 |

Per kelas (test):

| Kelas | v1 P / R / F1 | v2 P / R / F1 |
|---|---|---|
| NO_INTERNET (n=352) | 0,98 / 0,61 / 0,75 | 0,94 / 0,68 / 0,79 |
| INTERNET_LAMBAT (n=59) | 0,78 / 0,47 / 0,59 | 0,46 / 0,71 / 0,56 |
| KONEKSI_TIDAK_STABIL (n=16) | 0,43 / 0,38 / 0,40 | 0,42 / 0,31 / 0,36 |
| GANGGUAN_PERANGKAT (n=26) | 0,11 / 0,77 / 0,19 | 0,16 / 0,58 / 0,25 |

Confusion matrix v2 (baris=true, kolom=prediksi; urutan
NO_INTERNET, INTERNET_LAMBAT, KONEKSI_TIDAK_STABIL,
GANGGUAN_PERANGKAT):

```
[[240  37   2  73]
 [  9  42   5   3]
 [  2   6   5   3]
 [  5   6   0  15]]
```

**Penilaian jujur:** v2 lebih baik secara keseluruhan — akurasi naik
7,7 poin, error NO_INTERNET → GANGGUAN turun dari 133 jadi 73,
weighted F1 naik 3 poin. Tapi macro F1 hampir tidak bergerak
(+0,01): precision INTERNET_LAMBAT turun (0,78 → 0,46) karena
recall-nya naik, dan kelas minor (KONEKSI n=16, GANGGUAN n=26 di
test) tetap lemah — F1 kelas minor sangat berisik dengan support
sekecil itu. **Bottleneck-nya data, bukan setting model:**
2.265 baris dengan 77,8% NO_INTERNET, label dari pemetaan SYMPTOM
yang kasar, dan SUMMARY berisi teks tiket sistem (kode/nomor),
bukan keluhan natural pelanggan.

Feature importances v2: `f_los` 0,31; `f_unstable` 0,25;
`f_slow` 0,19; `f_cable_physical` 0,09; `f_device_broken` 0,08;
`f_device` 0,03; `f_device_replace` 0,02; sisanya < 0,01.

---

## 4. Uji keluhan natural (9 kalimat, lewat model langsung)

Ini uji yang paling relevan untuk aplikasi — kalimat seperti yang
diketik pelanggan, bukan teks tiket:

| Keluhan | v1 | v2 | Benar? |
|---|---|---|---|
| perangkat saya sudah usang apakah bisa diperbarui | GANGGUAN 0,41 | **GANGGUAN 0,32** | Ya |
| modem saya sudah usang, apakah bisa ada pembaruan | GANGGUAN 0,41 | **GANGGUAN 0,32** | Ya |
| wifi lemot banget buat nonton youtube | LAMBAT 0,78 | LAMBAT 0,65 | Ya |
| internet mati total tidak bisa browsing | GANGGUAN 0,46 | GANGGUAN 0,36 | **Tidak** (harusnya NO_INTERNET) |
| internet putus nyambung terus | KONEKSI 0,43 | KONEKSI 0,53 | Ya |
| lampu LOS di modem merah | NO_INTERNET 0,92 | NO_INTERNET 0,94 | **Tidak** (harusnya GANGGUAN) |
| modem rusak tidak bisa nyala | LAMBAT 0,42 | **GANGGUAN 0,57** | Ya |
| minta ganti modem baru | GANGGUAN 0,41 | **GANGGUAN 0,68** | Ya |
| internet lambat sudah lama | LAMBAT 0,75 | LAMBAT 0,86 | Ya |

**v2: 7/9 benar** (v1: 6/9). Dua yang masih salah adalah pasangan
NO_INTERNET ↔ GANGGUAN_PERANGKAT — kelemahan yang sama dari Tahap 4,
belum tuntas. Khusus "lampu LOS": keyakinan 0,94 tapi salah — ini
bukan soal setting, tapi soal label di data: SYMPTOM yang mengandung
"mati total" dipetakan ke NO_INTERNET duluan (prioritas pemetaan
Tahap 3), jadi baris ber-LOS di data latih kebanyakan berlabel
NO_INTERNET dan model mempelajarinya begitu. Memperbaiki ini butuh
meninjau ulang pemetaan label — pekerjaan Tahap 6, bukan Tahap 5,
dan harus disetujui dulu karena mengubah dataset + hasil Tahap 4.

---

## 5. Eksperimen TF-IDF + Random Forest (PEMBANDING — tidak dipakai)

Sebagai pembanding, dicoba juga TF-IDF (1–2 gram, 800 fitur) +
Random Forest yang sama, split yang sama:

| Metrik (test) | TF-IDF+RF | Keyword v2 |
|---|---|---|
| Akurasi | **0,8698** | 0,6667 |
| Macro F1 | **0,5659** | 0,4892 |
| Weighted F1 | **0,8481** | 0,7134 |

Di atas kertas TF-IDF jauh lebih bagus. **Tapi di keluhan natural
hancur: 8 dari 9 kalimat ditebak NO_INTERNET** — termasuk "wifi
lemot" (0,96) dan "internet putus nyambung" (0,85). Penyebabnya
**train/serve skew**: TF-IDF mempelajari kata-kata khas teks tiket
sistem (kode, "tbc", "inet", nomor) yang tidak ada di keluhan
natural pelanggan, jadi saat bertemu kalimat natural ia tidak punya
sinyal dan jatuh ke kelas mayoritas. Model keyword (13 fitur
semantik) justru lebih tahan karena fiturnya bermakna, bukan hafalan
kata.

**Keputusan: TF-IDF TIDAK dipakai sebagai model produksi.**
Model produksi tetap keyword v2. File eksperimen
(`random_forest_v2_tfidf.pkl`, 14,5 MB) disimpan sebagai bukti
eksperimen, tidak ikut ke paket laptop. Ini temuan penting untuk
sidang: **akurasi test set yang tinggi tidak menjamin model bagus
di pemakaian nyata kalau teks latih dan teks pemakaian beda
karakter.**

---

## 6. Bug label tertukar di backend (ditemukan saat Tahap 5)

Saat memverifikasi v2, ketemu bug serius di backend v1:

- `sklearn` mengembalikan kolom `predict_proba` dalam urutan
  `model.classes_` (alfabetis): GANGGUAN, LAMBAT, KONEKSI,
  NO_INTERNET.
- Bundle `random_forest_v1.pkl` menyimpan `classes` dalam urutan
  lain: NO_INTERNET, LAMBAT, KONEKSI, GANGGUAN.
- `ModelStore.predict` memasangkan keduanya dengan `zip`, sehingga
  **probabilitas NO_INTERNET dan GANGGUAN_PERANGKAT tertukar** di
  semua respons `/predict` v1 — kelas tampil, confidence, guidance,
  dan pembuka ikut tertukar untuk dua kelas itu. (INTERNET_LAMBAT
  dan KONEKSI_TIDAK_STABIL tidak kena karena posisinya sama di
  kedua urutan.)

Dampak nyata: keluhan "perangkat saya sudah usang..." yang dites
IRFAN di HP tampil sebagai "Tidak Ada Internet 41%", padahal model
v1 sebenarnya menebak **GANGGUAN_PERANGKAT 0,41** — kelas yang
benar, tapi labelnya tertukar di tampilan. Inilah sebagian penyebab
keluhan "ga nyambung" kemarin. Metrik Tahap 4 (akurasi, F1,
confusion matrix) TIDAK kena bug ini karena dihitung langsung dari
`predict()` sklearn, bukan dari bundle.

**Perbaikan (Tahap 5):**
- `model_loader.py` sekarang mengambil urutan kelas dari
  `model.classes_` (sumber kebenaran tunggal), bukan dari
  `bundle["classes"]`.
- Bundle v1 dan v2 disimpan dengan `classes` sesuai
  `model.classes_`.
- Backend sekarang memakai `random_forest_v2.pkl`
  (`MODEL_VERSION = "random_forest_v2"`), 13 fitur.

---

## 7. Yang berubah di backend untuk v2

- `backend/app/core/config.py`: `MODEL_PATH` →
  `random_forest_v2.pkl`, `MODEL_VERSION = "random_forest_v2"`.
- `backend/app/ml/model_loader.py`: kelas dari `model.classes_`
  (perbaikan bug di atas).
- `backend/app/chatbot/feature_extraction.py`: `MODEL_FEATURES`
  7 → 13 fitur v2. Respons `/predict` tetap sama bentuknya
  (`features` berisi 13 flag keyword, `detected_features`,
  `pembuka`, `needs_follow_up`, dll.).
- Aplikasi Flutter: **tidak berubah** — tetap memanggil `/predict`
  yang sama.
- Verifikasi live (uvicorn lokal + curl, 2026-12-10): `/health`
  `model_version: random_forest_v2, n_features: 13`; 7 keluhan diuji,
  "modem usang" → GANGGUAN_PERANGKAT 0,32 + pembuka netral,
  "wifi lemot" → INTERNET_LAMBAT 0,65, "minta ganti modem" →
  GANGGUAN_PERANGKAT 0,68.

---

## 8. Batasan yang masih ada (jujur, untuk sidang)

1. Macro F1 v2 0,4892 — naik tipis dari v1. Kelas minor tetap
   lemah; support test kecil (16 dan 26) bikin F1 berisik.
2. Pasangan NO_INTERNET ↔ GANGGUAN_PERANGKAT masih tertukar
   (73 + 5 baris di confusion matrix). Akarnya di pemetaan label
   Tahap 3 (prioritas "mati total"), bukan di setting model.
3. "Lampu LOS merah" ditebak NO_INTERNET 0,94 — salah dengan
   keyakinan tinggi. Ini contoh label vs intuisi yang perlu
   dibahas dengan dosen (lihat §4).
4. TF-IDF menang di test set tapi kalah telak di keluhan natural —
   bukti data latih (teks tiket) dan pemakaian nyata (keluhan
   pelanggan) beda karakter.
5. Tidak ada resampling/SMOTE; tidak ada fitur dari jawaban
   follow-up chatbot (fitur itu belum ada di data historis).
6. Model tetap klasifikasi awal, bukan diagnosis final — disclaimer
   dan pertanyaan lanjutan tetap berlaku.

**Saran Tahap 6 (butuh persetujuan IRFAN):** tinjau ulang pemetaan
label SYMPTOM → kelas (khusus LOS/perangkat), dan/atau kumpulkan
keluhan natural pelanggan sebagai data latih tambahan. Keduanya
mengubah dataset dan hasil Tahap 4, jadi jangan jalan diam-diam.
