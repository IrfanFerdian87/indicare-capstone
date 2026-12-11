INDICARE — PAKET BUKTI TRAINING (buat bimbingan)
================================================

Isi paket ini: kode + data + model Random Forest INDICARE, supaya dosen
bisa JALANKAN SENDIRI trainingnya dan lihat angka akurasinya keluar —
bukan cuma percaya laporan.

YANG ADA DI DALAM
---------------
- latih_v1.py   : training model v1 (Tahap 4) — 7 fitur, 3 pembanding (A/B/C)
- latih_v2.py   : training model v2 (Tahap 5) — 13 fitur + GridSearchCV tuning
- cek_model.py  : cek cepat model yang sudah jadi, TANPA training ulang
- preprocessing.py : aturan keyword fitur (dipakai kedua script latih)
- data/indicare_v1_features.csv : 2.265 baris, 7 fitur + label
- data/indicare_v2_features.csv : 2.265 baris, 13 fitur + label
- model/random_forest_v1.pkl    : model v1 yang sudah dilatih
- model/random_forest_v2.pkl    : model v2 yang sudah dilatih
- hasil-yang-diharapkan/ : tahap4-metrics.json + tahap5-metrics.json
  (angka yang seharusnya keluar kalau training dijalankan ulang)

CATATAN PENTING — PRIVASI
-------------------------
Paket ini SENGAJA tidak berisi data pelanggan mentah. Yang ada di sini
hanya angka fitur (0/1) + label + nomor tiket — tidak ada nama, alamat,
nomor HP, NIK, atau isi keluhan asli. File master data (MASTER_DATA_0_sh3m.xlsx,
20.650 baris) TIDAK disertakan dan JANGAN dibagikan; itu data kerja perusahaan.
Kalau dosen minta lihat data mentahnya, tunjukkan proses audit di laporan
BAB IV saja, jangan kirim file master-nya.

CARA JALANIN (di laptop Windows)
--------------------------------
1. Extract zip ini ke folder, misal C:\Users\Dell\indicare-training
2. Buka Command Prompt di folder itu, lalu:
       pip install -r requirements.txt
   (butuh Python 3.10+. Kalau pip-nya error, coba: py -m pip install -r requirements.txt)
3. Cek cepat dulu (beberapa detik, tanpa training):
       python cek_model.py
   Harusnya keluar:
       v1 test : accuracy 0,5894 | macro F1 0,4817 | weighted F1 0,6835
       v2 test : accuracy 0,6667 | macro F1 0,4892 | weighted F1 0,7134
       9 keluhan natural (v2): 7 dari 9 benar
4. Training ulang v1 (sekitar 1-3 menit):
       python latih_v1.py
   Harusnya keluar Model A accuracy 0,5894, macro F1 0,4817,
   weighted F1 0,6835, dan CV 5-fold macro F1 0,4761.
   Hasilnya tersimpan di folder hasil/ (tahap4-metrics.json) dan
   model/ (random_forest_v1.pkl ditimpa dengan hasil yang sama).
5. Training ulang v2 (paling lama, sekitar 5-15 menit — jangan ditutup):
       python latih_v2.py
   Harusnya keluar best params n_estimators=300, max_depth=None,
   min_samples_leaf=2, max_features='sqrt', class_weight='balanced_subsample',
   best CV macro F1 0,522, lalu v2 test accuracy 0,6667, macro F1 0,4892,
   weighted F1 0,7134, dan 7 dari 9 keluhan natural benar.
   Hasilnya tersimpan di hasil/tahap5-metrics.json.

KENAPA ANGKA v2 LEBIH BAGUS TAPI MACRO F1 CUMA NAIK DIKIT?
----------------------------------------------------------
Karena datanya timpang (NO_INTERNET 77,8%, KONEKSI_TIDAK_STABIL cuma 77
baris). Accuracy naik banyak (0,59 -> 0,67) karena kelas mayoritas membaik,
tapi macro F1 — rata-rata F1 keempat kelas — cuma naik 0,48 -> 0,49 karena
kelas minoritas tetap susah (support di data uji cuma 16 dan 26 baris).
Ini dijelaskan jujur di laporan BAB IV Subbab 4.5-4.6 dan 4.9.

KENAPA NGGAK PAKAI TF-IDF? (akurasi 0,87 kan lebih tinggi)
----------------------------------------------------------
Sudah dicoba di Tahap 5: TF-IDF + Random Forest memang 0,87 di data uji,
tapi 8 dari 9 keluhan natural malah diprediksi NO_INTERNET. Soalnya teks
latih itu singkatan tiket sistem ("tbc", "inet", kode-kode), bukan bahasa
pelanggan. Model keyword v2 yang dipakai, karena di keluhan natural dia
yang paling benar (7/9). Penjelasan lengkapnya ada di laporan BAB IV 4.5.

KALAU DOSEN NANYA
-----------------
- "Datanya dari mana?" -> MASTER_DATA 2026, 20.650 baris, sheet REKAP
  HARIAN NEW; setelah filter (2026 + CUSTOMER + INTERNET + 4 kelas)
  jadi 2.265 baris. Detail audit ada di laporan BAB IV 4.1.
- "Labelnya dari mana?" -> Dipetakan dari kolom SYMPTOM, BUKAN dari
  SUMMARY (anti-sirkular: label dari SYMPTOM, fitur dari SUMMARY).
  1.018 baris LAINNYA dan 173 UNMAPPED dibuang untuk v1.
- "Kenapa kelasnya timpang?" -> Memang begitu distribusi keluhannya di
  data; ditangani pakai class_weight balanced_subsample, bukan SMOTE.
- "Kenapa LOS merah diprediksi NO_INTERNET 0,94?" -> Sinyal LOS cuma
  ada di SUMMARY, bukan SYMPTOM, jadi nggak bisa dilabel ulang tanpa
  sirkular. LOS itu gejala "tidak ada internet" buat pelanggan. Ada di
  laporan BAB IV 4.6.
- "Kenapa 'internet mati total' salah?" -> Polanya cuma 19 baris di data
  (NO_INTERNET 14, sisanya nyebar), prediksinya near-tie 0,36. Sistem
  menanganinya lewat pertanyaan lanjutan (keyakinan < 0,50).
