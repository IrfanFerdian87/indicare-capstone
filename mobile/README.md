# INDICARE — Aplikasi Mobile (Flutter)

Aplikasi laporan gangguan IndiHome untuk area Cideng. Alur 4 langkah
sesuai SOP:

1. **Nomor Internet** — pelanggan memasukkan nomor internet 12 digit.
   Aplikasi memverifikasi lewat `GET /customer/{service_no}` dan
   menampilkan nama, alamat, dan sektor pelanggan. Nomor yang tidak
   ketemu di data tetap bisa lanjut dengan alamat yang diketik manual.
2. **Keluhan** — chat seperti biasa; aplikasi mengirim teks keluhan ke
   `POST /predict` dan menampilkan kelas gangguan dari model Random
   Forest v1 beserta panduan penanganan awal. Kalimat pertama pesan
   bot diambil dari field `pembuka` di respons API (3 varian per
   kelas, dipilih deterministik dari teks keluhan), disusul info kelas
   + keyakinan dengan bahasa yang menyesuaikan tingkat keyakinan —
   jadi tidak template. API lama tanpa field ini memakai kalimat
   lama sebagai fallback.
3. **Lokasi** — konfirmasi alamat perbaikan (dari lookup, bisa diedit).
4. **Penanganan (triase)** — panel "Pemeriksaan Sistem" (data dari
   `GET /system-status`, berlabel SIMULASI — lihat di bawah), lalu
   panduan penanganan jarak jauh + pertanyaan "Apakah sudah dicoba
   dan gangguan masih ada?". Kalau sudah teratasi, laporan selesai
   tanpa kunjungan teknisi. Kalau masih ada gangguan, aplikasi
   menampilkan teknisi yang ditugaskan (teknisi terakhir dari data,
   dicocokkan ke roster) — hanya nama dan sektor, **nomor HP tidak
   ditampilkan**. Kalau tidak ada teknisi di data, tertulis "Teknisi
   akan ditentukan oleh tim Cideng" — nama teknisi tidak dikarang.
   Di bawah kartu teknisi ada tombol **"Buat Laporan & Lacak"**
   yang membuat tiket laporan (`POST /tickets`) dan menampilkan
   nomor tiketnya.

## Lacak Laporan (pelacakan progres tiket)

Setelah laporan dibuat, pelanggan bisa melihat progresnya di layar
**Lacak Laporan**: nomor tiket (format `IND-YYYYMMDD-XXXX`),
detail laporan, dan timeline 6 status — Diterima → Ditugaskan →
Dalam Perjalanan → Tiba di Lokasi → Selesai → Terkonfirmasi
Teratasi. Status yang sudah dilewati tercentang, status aktif
disorot, sisanya abu-abu. Layar ini **selalu mengambil data tiket
segar dari server begitu dibuka** (GET /tickets/{id} di initState,
dengan loading sebentar) — jadi status yang tampil tidak basi
meskipun layar dibuka ulang setelah teknisi memajukan progres di
sistem. Ada tombol **"Perbarui Progres"** (memanggil
`GET /tickets/{id}` lagi) dan kartu teknisi + tombol **"Chat
dengan Teknisi"**.

Setelah status **Selesai**, aplikasi menanyakan **"Apakah
gangguan sudah teratasi?"** — ketuk **"Ya, sudah teratasi"** untuk
menutup laporan (`PATCH /tickets/{id}/confirm {"teratasi": true}`
→ status TERKONFIRMASI, final). Kalau ketuk **"Belum, masih
gangguan"**, status kembali ke Dalam Perjalanan dan backend
mengirim pesan otomatis di chat tiket supaya teknisi
menindaklanjuti; tiket lalu bisa maju lagi sampai selesai dan
dikonfirmasi ulang.

Ada dua cara membuka layar ini:

1. Dari langkah 4, setelah laporan dibuat: tombol
   **"Lihat Progres Laporan"**.
2. Dari langkah 1 (tanpa buat laporan baru): bagian **"Lacak
   Laporan"** di bawah formulir nomor internet — masukkan nomor
   tiket (mis. `IND-20261210-0001`) lalu ketuk "Lacak Laporan".

Progres tiket diubah dari **Panel Teknisi di web dummy**
(`http://127.0.0.1:8000/dummy-dashboard`): daftar laporan dengan
tombol "Majukan" per tiket. Panel ini memerankan teknisi saat
demo — bukan aplikasi teknisi asli. Status tidak bisa lompat:
hanya satu langkah berikutnya yang ditawarkan. Kalau status sudah
Selesai, tombol "Majukan" tidak ditawarkan (tulisannya "Menunggu
konfirmasi pelanggan") — langkah terakhir hanya bisa dilakukan
pelanggan dari aplikasi. Perubahan langsung terlihat di aplikasi
lewat tombol "Perbarui Progres" — dan layar Lacak Laporan juga
mengambil data segar setiap kali dibuka.

## Dokumentasi Perangkat (foto SN ONT)

Di layar Lacak Laporan ada seksi **"Dokumentasi Perangkat"** untuk
penggantian modem: dua slot foto — **"Foto SN ONT Lama (sebelum
ganti)"** dan **"Foto SN ONT Baru (sesudah ganti)"**. Tiap slot
punya thumbnail (ketuk untuk memperbesar), kolom ketik nomor SN
(opsional), dan tombol "Pilih Foto" (kamera atau galeri — paket
`image_picker`). Kalau kedua nomor SN terisi, aplikasi
menampilkan perbandingan lama vs baru ("Berbeda — sesuai
penggantian modem" atau "Sama — periksa kembali").

Foto diunggah ke `POST /tickets/{id}/photos` (multipart: jenis
"sn_lama"/"sn_baru", file gambar maks 5 MB, `sn_tertulis`
opsional) dan disimpan lokal di server laptop
(`backend/app/data/photos/{ticket_id}/`), bukan cloud. Teknisi
juga bisa mengunggah dari form di Panel Teknisi web dummy; foto
tampil di dashboard per tiket. Kalau SN ONT tercatat di data
master, nomornya ditampilkan sebagai referensi di seksi ini.

## Chat dengan Teknisi (di dalam aplikasi, bukan WhatsApp)

## Chat dengan Teknisi (di dalam aplikasi, bukan WhatsApp)

Demi privasi, pelanggan dan teknisi chat **di dalam aplikasi
INDICARE saja** — nomor HP tidak ditampilkan dan tidak
dipertukarkan. Dari layar Lacak Laporan, ketuk **"Chat dengan
Teknisi"** (tombol nonaktif kalau teknisi belum ditugaskan).
Aplikasi memakai `POST /tickets/{id}/messages` untuk mengirim
(pengirim "pelanggan") dan `GET /tickets/{id}/messages` dengan
polling tiap 5 detik untuk mengambil balasan (tidak ada
WebSocket). Teknisi membalas dari **kotak chat di Panel Teknisi
web dummy** — satu kotak per laporan, di bawah tabel daftar
laporan.

## Pasang di laptop (Windows)

```bat
cd C:\Users\Dell
rmdir /s /q test_aja
flutter create indicare
```

Salin file `lib/main.dart` dari folder ini ke `C:\Users\Dell\indicare\lib\main.dart`
(menimpa file bawaan `flutter create`), lalu:

```bat
cd indicare
flutter pub add http image_picker
```

> `url_launcher` (dulu dipakai tombol WhatsApp/Telepon) tidak lagi
> dipakai — chat teknisi sekarang di dalam aplikasi. Kalau dulu
> sudah terpasang, boleh dibiarkan atau dilepas dengan
> `flutter pub remove url_launcher`.

## Menjalankan

1. Jalankan backend API di laptop (dari folder proyek INDICARE):

```bat
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

2. Teruskan port ke HP lewat USB debugging (supaya `127.0.0.1:8000` di HP
   sampai ke laptop):

```bat
adb reverse tcp:8000 tcp:8000
```

   Alternatif kalau HP dan laptop satu WiFi: ganti `_apiBaseUrl` di
   `lib/main.dart` dengan IP LAN laptop, contoh `http://192.168.1.5:8000`.

3. Jalankan di HP:

```bat
flutter run -d f86446fd
```

## Panel Pemeriksaan Sistem (SIMULASI)

Panel di langkah 4 menampilkan status jalur, ODP terdekat, SN ONT,
redaman, sinkronisasi terakhir, dan jam pemeriksaan. Datanya dibaca
dari endpoint `GET /system-status/{service_no}` — BUKAN nilai hardcode di
aplikasi dan BUKAN pengukuran jaringan nyata.

Data yang sama tampil di halaman web dummy `GET /dummy-dashboard`
(buka di browser: `http://127.0.0.1:8000/dummy-dashboard`) — tabel
status simulasi beberapa nomor contoh, dengan banner besar
"SIMULASI — bukan sistem jaringan nyata". Halaman ini gunanya buat
demo: dosen bisa membuka web-nya dan melihat "sistem" yang dibaca
aplikasi.

Nilai simulasi diturunkan secara deterministik dari nomor internet
(hash SHA-256), jadi nomor yang sama selalu menampilkan nilai yang
sama. **Pengecualian: SN ONT adalah data asli dari master data**
(bukan simulasi) dan ditampilkan dengan label "dari data master".
ODP terdekat selalu "Tidak tercatat di data" karena dataset tidak
punya data ODP (tidak ada kolom ODP di master data — jangan
dikarang).

## Batasan (jujur)

- **Tidak ada akses ke sistem jaringan asli.** Akses ke sistem
  assurance asli dilarang perusahaan; akses asli butuh VPN
  GlobalProtect yang harus aktif terus. Integrasi ke sistem asli
  adalah pekerjaan lanjutan yang butuh otorisasi perusahaan dan
  sengaja tidak dilakukan di capstone ini. Arsitekturnya dibuat
  supaya nanti tinggal mengganti endpoint dummy `GET /system-status`
  dengan endpoint sistem asli (kontrak respons sama) tanpa mengubah
  aplikasi.
- Model yang dipakai adalah Random Forest v1 (accuracy 0,59, macro F1 0,48).
  Kelas GANGGUAN_PERANGKAT masih paling lemah — aplikasi menampilkan
  persentase keyakinan secara jujur dan menandai bila perlu pertanyaan
  lanjutan.
- Data pelanggan mentok 8 Oktober 2026 — pelanggan pasang baru setelah
  itu tidak ketemu di lookup dan lanjut dengan alamat manual.
- NIK tidak pernah ditampilkan di aplikasi. Teknisi yang tampil adalah
  teknisi terakhir yang menangani (dari data), bukan teknisi tetap.
- Riwayat laporan tersimpan di file JSON di backend
  (`backend/app/data/tickets.json`), bukan MySQL — MySQL dan login
  adalah langkah terpisah nanti.

## Desain

Tampilan dibuat seperti aplikasi layanan pelanggan sungguhan: latar putih,
header biru gelap, aksen merah IndiHome, tanpa emoji dan tanpa gradasi
mencolok. Ada indikator 4 langkah di atas layar, gelembung pesan, tombol
keluhan umum (quick reply), indikator mengetik, kartu hasil klasifikasi
(kelas, persentase keyakinan, langkah penanganan awal), dan kartu
ringkasan laporan + teknisi di akhir.
