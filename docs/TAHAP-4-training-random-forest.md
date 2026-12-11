# INDICARE — TAHAP 4: Training Random Forest

Tanggal: 2026-12-08
Status: **Selesai — menunggu persetujuan untuk Tahap 5**
Persetujuan Tahap 3 (oleh user, 2026-12-08, "coba tahap 4"):
1. Desain anti-sirkular: fitur dari SUMMARY, label dari SYMPTOM.
2. Buang saat training: classification_flag, technology, customer_segment, reported_month.
3. Dataset training: `ml/data/processed/indicare_v1_features.csv`, 2.265 baris.

## 1. Setup training

- File: `ml/data/processed/indicare_v1_features.csv` — 2.265 baris.
- Fitur model utama (7, biner 0/1, dari SUMMARY): `f_no_internet`, `f_slow`,
  `f_unstable`, `f_device`, `f_los`, `f_cable_physical`, `f_voice_issue`.
- Yang dibuang: `incident_id`, `reported_month`, `customer_segment`,
  `technology`, `classification_flag` — sesuai persetujuan di atas.
- Split: stratified 80:20, `random_state=42`.
  Train 1.812 baris (NO_INTERNET 1.410, INTERNET_LAMBAT 235,
  GANGGUAN_PERANGKAT 106, KONEKSI_TIDAK_STABIL 61),
  test 453 baris (352 / 59 / 26 / 16).
- Model utama: `RandomForestClassifier(n_estimators=300,
  class_weight="balanced_subsample", random_state=42, n_jobs=-1)`,
  scikit-learn 1.9.1, Python 3.12 (venv `workspace/indicare/.venv`).
- Script: `ml/notebooks/04-train-random-forest.py`
  (output mentah: `docs/tahap4-output.txt`, metrik: `docs/tahap4-metrics.json`).
- Model tersimpan: `ml/models/random_forest_v1.pkl` (2,0 MB)
  — berisi model, daftar fitur, urutan kelas, dan metadata training.
- Tidak ada resampling / SMOTE, tidak ada fitur baru, tidak ada data yang dikarang.
  Semua angka di bawah ini adalah hasil run nyata, bukan target.

## 2. Hasil model utama (A — 7 fitur, class_weight=balanced_subsample)

| Metrik | Nilai |
|---|---:|
| Accuracy (test, n=453) | 0,5894 |
| Macro F1 | 0,4817 |
| Weighted F1 | 0,6835 |
| CV 5-fold macro F1 (train) | 0,4761 ± 0,0249 (fold: 0,5060 / 0,4797 / 0,4335 / 0,4937 / 0,4675) |

Per kelas (test):

| Kelas | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| NO_INTERNET | 0,98 | 0,61 | 0,75 | 352 |
| INTERNET_LAMBAT | 0,78 | 0,47 | 0,59 | 59 |
| KONEKSI_TIDAK_STABIL | 0,43 | 0,38 | 0,40 | 16 |
| GANGGUAN_PERANGKAT | 0,11 | 0,77 | 0,19 | 26 |

Confusion matrix (baris = benar, kolom = prediksi;
urutan NO_INTERNET, INTERNET_LAMBAT, KONEKSI_TIDAK_STABIL, GANGGUAN_PERANGKAT):

```
[[213   2   4 133]
 [  3  28   4  24]
 [  0   1   6   9]
 [  1   5   0  20]]
```

Feature importances (model utama):

| Fitur | Importance |
|---|---:|
| f_los | 0,3029 |
| f_unstable | 0,2745 |
| f_slow | 0,2154 |
| f_cable_physical | 0,1062 |
| f_device | 0,0536 |
| f_no_internet | 0,0352 |
| f_voice_issue | 0,0122 |

## 3. Ablasi dan pembanding

### B. Ablasi — 5 fitur kuat saja (tanpa f_device, f_voice_issue), balanced
Accuracy 0,5894, macro F1 0,4779, weighted F1 0,6828.
Per kelas hampir identik dengan model utama
(NO_INTERNET F1 0,75; LAMBAT 0,58; TIDAK_STABIL 0,38; PERANGKAT 0,20).
Kesimpulan: f_device dan f_voice_issue praktis tidak menambah apa-apa,
sesuai prediksi Tahap 3 (f_device hampir konstan, f_voice_issue ~0).

### C. Pembanding — 7 fitur, tanpa class_weight
Accuracy 0,8389, macro F1 0,4517, weighted F1 0,7980.
NO_INTERNET recall 0,99 (F1 0,92), tapi GANGGUAN_PERANGKAT
precision/recall/F1 = 0,00 — kelas itu tidak pernah diprediksi sama sekali
(24 dari 26 baris PERANGKAT test diklasifikasi sebagai NO_INTERNET).
Kesimpulan: accuracy 0,84 di sini menipu — itu cuma efek kelas mayoritas
(77,8% NO_INTERNET). Macro F1-lah yang jujur untuk data tidak seimbang ini,
dan model tanpa bobot kelas justru lebih buruk di macro F1 (0,4517 vs 0,4817).

## 4. Interpretasi jujur

1. **Model v1 lemah, dan itu sudah diprediksi Tahap 3.** Sinyal di SUMMARY
   memang lemah: 267 baris (11,8%) tidak punya keyword sama sekali.
2. **Kelemahan terbesar: GANGGUAN_PERANGKAT.** Precision 0,11 —
   model memprediksi PERANGKAT 166 kali di test, hanya 20 yang benar.
   133 dari 352 NO_INTERNET yang sebenarnya ikut salah masuk PERANGKAT.
   Dengan `class_weight=balanced`, baris tanpa sinyal cenderung didorong
   ke kelas minoritas. Recall PERANGKAT 0,77 itu dibeli dengan
   false positive yang sangat banyak.
3. **NO_INTERNET kuat di precision (0,98) tapi bocor di recall (0,61).**
   Kalau model bilang NO_INTERNET, hampir selalu benar; tapi 39% kasus
   NO_INTERNET yang sebenarnya tidak ketangkap.
4. **INTERNET_LAMBAT dan KONEKSI_TIDAK_STABIL sedang.**
   F1 0,59 dan 0,40 — sesuai sinyal f_slow dan f_unstable di Tahap 3.
5. **CV konsisten dengan test** (macro F1 CV 0,4761 vs test 0,4817),
   jadi hasil ini bukan kebetulan split. Modelnya stabil — stabil lemah.
6. **Support test kelas minoritas sangat kecil** (TIDAK_STABIL 16,
   PERANGKAT 26), jadi metrik per kelas mereka tidak stabil:
   satu baris test berubah bisa menggeser F1 beberapa poin.
   Jangan over-interpretasi digit kedua F1 kelas minoritas.
7. **Yang TIDAK boleh diklaim dari hasil ini:** model ini belum layak
   dipakai sebagai satu-satunya penentu klasifikasi tanpa
   pertanyaan lanjutan chatbot (Tahap 1, F4/F6) dan tanpa
   pernyataan batasan ke pelanggan. Justru karena itu alur
   percakapan bertahap penting: fitur yang dikumpulkan lewat
   pertanyaan lanjutan harus lebih kaya daripada 7 keyword SUMMARY ini.

## 5. Yang TIDAK dilakukan di Tahap 4

- Tidak ada tuning hyperparameter (n_estimators, max_depth, dll. masih default
  kecuali yang tertulis di Bagian 1) — itu pekerjaan Tahap 5 jika disetujui.
- Tidak ada penambahan fitur dari data teknisi / penyebab final / PII.
- Tidak ada klaim bahwa model ini final. Ini model v1, baseline yang jujur.

## 6. File yang dibuat

- `ml/notebooks/04-train-random-forest.py` — script training (rerunnable).
- `ml/models/random_forest_v1.pkl` — model + metadata.
- `docs/tahap4-output.txt` — output mentah run.
- `docs/tahap4-metrics.json` — metrik terstruktur.
- `docs/TAHAP-4-training-random-forest.md` — file ini.
- `.venv/` — environment Python proyek (scikit-learn 1.9.1, pandas 3.1.2).

Cara menjalankan ulang:

```bash
cd workspace/indicare
.venv/bin/python ml/notebooks/04-train-random-forest.py
```

## 7. Persetujuan untuk lanjut

Tahap 5 baru dimulai setelah Tahap 4 ini disetujui. Yang perlu disetujui:
1. Model utama A (7 fitur, balanced) sebagai model v1, dengan
   kelemahan di Bagian 4 ditulis apa adanya di laporan?
2. Arah perbaikan Tahap 5: evaluasi error mendalam + uji tuning
   sederhana (dan/atau pengayaan fitur lewat pertanyaan lanjutan chatbot),
   bukan mengarang data atau menaikkan angka?
