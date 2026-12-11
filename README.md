# INDICARE — Integrasi Model Machine Learning Berbasis Random Forest pada Aplikasi Mobile untuk Klasifikasi dan Penanganan Gangguan IndiHome

Chatbot hybrid berbahasa Indonesia untuk pelanggan IndiHome area **Cideng, Jakarta Pusat**: pelanggan
menceritakan keluhan lewat chat di aplikasi Flutter, model **Random Forest** mengklasifikasikan jenis
gangguan (4 kelas), aplikasi memberi panduan penanganan awal, dan kalau belum teratasi laporan diteruskan
ke teknisi sektor yang sesuai — lengkap dengan pelacakan tiket, chat di dalam aplikasi, dan riwayat
perbaikan.

> **REPO INI PRIVATE.** Jangan diubah jadi publik tanpa membersihkan dulu: dokumen di `docs/`
> memuat nomor internet contoh dari data asli, dan data pelanggan **tidak boleh** masuk repo
> (lihat bagian Data & Privasi di bawah).

## Status (11 Desember 2026)

- **Tahap 1–6 selesai**: analisis kebutuhan & arsitektur, audit dataset, feature engineering,
  training Random Forest v1, pelatihan ulang v2, tinjauan label.
- **Model produksi: Random Forest v2** — akurasi **0,6667**, macro F1 **0,4892**, weighted F1 **0,7134**
  (test split 453 baris); 7 dari 9 keluhan natural berbahasa manusia diklasifikasi benar.
- **Backend FastAPI + aplikasi Flutter** sudah jalan dan dites di HP Android (API di laptop,
  HP nyambung lewat `adb reverse`).
- **Fitur riwayat perbaikan**: teknisi menutup tiket dengan gangguan aktual + penyebab + tindakan;
  pelanggan melihat ringkasannya di aplikasi, teknisi melihat lengkapnya di dashboard web dummy.
- **Belum dikerjakan**: MySQL (tiket masih file JSON), autentikasi, deployment.

## Struktur

```
backend/            FastAPI: /predict, /customer, /technicians, /system-status,
                    /tickets (+ close/confirm/chat/foto), /dummy-dashboard
mobile/             Aplikasi Flutter (lib/main.dart) + logo
ml/                 Training: preprocessing, notebooks Tahap 2–6, model v1/v2,
                    ml/training/ = paket runnable buat dosen (cek_model.py dulu)
docs/               Tahap 1–6, BACKEND-API-fastapi.md, analisis lookup & sektor
Laporan/            Laporan capstone (DOCX, 45 halaman, per 11 Des 2026)
```

## Cara jalanin backend (API)

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# cek: http://127.0.0.1:8000/health  → {"status":"ok","model_version":"random_forest_v2",...}
# dashboard: http://127.0.0.1:8000/dummy-dashboard
# Swagger:   http://127.0.0.1:8000/docs
```

**Data:** backend butuh `backend/app/data/lookup_cideng.json` (lookup pelanggan) dan
`backend/app/data/technicians.json` (roster teknisi). Repo ini hanya berisi versi **contoh**
(`*.sample.json`, 2 entri palsu) supaya API bisa jalan. Untuk demo dengan data asli, copy file
asli ke nama tanpa `.sample` di laptop masing-masing — file asli **tidak masuk repo**
(digitorkan `.gitignore`). Tanpa file itu API tidak bisa start.

## Cara jalanin aplikasi Flutter

```bash
flutter create indicare
# copy mobile/lib/main.dart → indicare/lib/main.dart
# copy mobile/assets/logo_indicare.png → indicare/assets/logo_indicare.png
# ikon aplikasi: dari paket logo (indicare-logo-paket.zip) — copy folder
# android + assets-nya, atau pakai flutter_launcher_icons
flutter pub add http image_picker
# di pubspec.yaml tambahkan: flutter > assets > - assets/logo_indicare.png
flutter run -d <id-hp>          # HP nyambung ke API laptop via: adb reverse tcp:8000 tcp:8000
```

## Cara jalanin training (bukti akurasi)

```bash
cd ml/training
pip install -r requirements.txt
python cek_model.py     # hitungan detik — reproduksi akurasi v1 & v2 + 9 keluhan
python latih_v1.py      # latih ulang v1 dari nol
python latih_v2.py      # latih ulang v2 dari nol (GridSearchCV, ±1–2 menit)
```

Angka yang diharapkan ada di `ml/training/hasil-yang-diharapkan/`.

## Data & Privasi — baca dulu

- **Yang TIDAK ada di repo (dan tidak boleh di-commit):** master data pelanggan
  (`MASTER_DATA_0_sh3m.xlsx`, 20.650 baris), `master-clean.xlsx`, `lookup_cideng.json`
  asli (4.809 pelanggan: nama, alamat, sektor, SN ONT), `technicians.json` asli
  (nama + nomor HP teknisi), `tickets.json`, foto tiket, `daftar-no-internet-cideng.csv`.
  Semuanya sudah masuk `.gitignore` — kalau `git status` menampilkan file-file itu,
  **jangan** `git add`.
- **Yang ADA di repo tapi mengandung data contoh dari data asli:** dokumen di `docs/`
  (nomor internet + nama contoh). Itu alasan repo ini harus tetap **private** dan hanya
  untuk anggota kelompok + dosen pembimbing.
- **Aturan model (anti-sirkular):** label hanya dari kolom `SYMPTOM`, fitur hanya dari
  kolom `SUMMARY`. Temuan teknisi, penyebab akhir, dan status penyelesaian **dilarang**
  jadi fitur — riwayat penutupan tiket hanya untuk ditampilkan, bukan untuk training.
- **SIMULASI:** panel "Pemeriksaan Sistem" dan dashboard web memakai data dummy
  (label SIMULASI). Akses sistem jaringan asli dilarang perusahaan (butuh VPN
  GlobalProtect + otorisasi). Paket internet juga dummy. SN ONT adalah data asli
  dari master data; ODP tidak ada di data ("tidak tercatat di data", jangan dikarang).

## Kelas gangguan

`NO_INTERNET` (Tidak Ada Internet), `INTERNET_LAMBAT` (Internet Lambat),
`KONEKSI_TIDAK_STABIL` (Koneksi Putus-Nyambung), `GANGGUAN_PERANGKAT` (Gangguan Perangkat).
`LAINNYA` adalah jalur pelaporan alternatif, bukan kelas model.

## Kontak

Capstone Project — Teknik Informatika, Universitas Mercu Buana. Area: Cideng, Jakarta Pusat.
