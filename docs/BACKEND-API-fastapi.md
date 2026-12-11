# INDICARE — Backend API (FastAPI)

Implementasi Backend API supaya aplikasi Flutter bisa memakai model
Random Forest v1. Dibuat 2026-12-10. Ini BUKAN Tahap 5 (evaluasi
error/tuning model, masih ditahan) dan tidak diberi nomor Tahap baru.

## Yang dikerjakan

- FastAPI app yang memuat `ml/models/random_forest_v1.pkl` SEKALI saat
  startup dan menyimpannya di memori.
- `GET /health` — status server + info model.
- `POST /predict` — klasifikasi keluhan dari teks Bahasa Indonesia.
- `GET /customer/{service_no}` — lookup pelanggan Cideng (nama,
  alamat, sektor, teknisi terakhir + kecocokan ke roster).
- `GET /technicians?sector=1|2|3` — roster teknisi per sektor.
- `GET /system-status/{service_no}` — status sistem (SIMULASI,
  data dummy — bukan pengukuran jaringan nyata)
- `GET /dummy-dashboard` — halaman web dummy monitoring (SIMULASI)
- Chat di dalam aplikasi (bukan WhatsApp): `POST /tickets/{id}/messages`
  dan `GET /tickets/{id}/messages` — pesan pelanggan-teknisi per
  tiket, disimpan di `tickets.json`; teknisi membalas dari kotak
  chat di Panel Teknisi web dummy. Nomor HP tidak dipertukarkan
  (privasi). Tanpa WebSocket — aplikasi memakai polling.
- Data lookup (4.809 pelanggan) dan roster (28 teknisi) dimuat
  sekali saat startup, bersama model.
- Fitur diekstrak dengan aturan Tahap 3 yang persis sama
  (`ml/preprocessing.py`, fungsi `extract_features`) — dipakai ulang
  lewat import, bukan disalin dan bukan keyword baru.
- Panduan penanganan awal per kelas dari template Tahap 1 Bagian 4.5.
- Tanpa LLM, tanpa API eksternal, tanpa data teknisi / penyebab
  final / PII sebagai fitur.

## Cara menjalankan

```bash
cd backend
../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dependensi ada di `backend/requirements.txt` (sudah terpasang di
`.venv`): fastapi 0.166.0, uvicorn 0.56.0, scikit-learn 1.9.1,
pandas 3.1.2, joblib 1.6.0.

> Catatan: server harus dijalankan dari folder `backend/` (perintah
> di atas). Model dicari lewat jalur absolut dari lokasi file
> konfigurasi, jadi tetap ketemu dari mana pun dijalankan.

## Endpoint

### GET /health

```bash
curl http://127.0.0.1:8000/health
```

```json
{
  "status": "ok",
  "model_loaded": true,
  "model_version": "random_forest_v1",
  "n_features": 7,
  "features": [
    "f_no_internet", "f_slow", "f_unstable", "f_device",
    "f_los", "f_cable_physical", "f_voice_issue"
  ],
  "classes": [
    "NO_INTERNET", "INTERNET_LAMBAT",
    "KONEKSI_TIDAK_STABIL", "GANGGUAN_PERANGKAT"
  ]
}
```

### POST /predict

Request (JSON, `summary` wajib string tidak kosong):

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"summary": "wifi lemot banget buat nonton youtube"}'
```

Response:

```json
{
  "predicted_class": "INTERNET_LAMBAT",
  "probabilities": {
    "NO_INTERNET": 0.0243,
    "INTERNET_LAMBAT": 0.7777,
    "KONEKSI_TIDAK_STABIL": 0.1912,
    "GANGGUAN_PERANGKAT": 0.0068
  },
  "confidence": 0.7777,
  "features": {
    "f_no_internet": 0, "f_slow": 1, "f_unstable": 0, "f_device": 1,
    "f_los": 0, "f_cable_physical": 0, "f_voice_issue": 0
  },
  "detected_features": ["f_slow", "f_device"],
  "guidance": {
    "title": "Internet lambat",
    "steps": [
      "Cek jumlah perangkat yang sedang terhubung ke WiFi.",
      "Tutup aplikasi berat atau streaming di perangkat lain untuk sementara.",
      "Restart router, lalu uji lagi di satu perangkat yang dekat dengan router.",
      "Coba pindah lebih dekat ke router untuk memastikan bukan masalah jarak/sinyal WiFi."
    ],
    "note": "Ini adalah klasifikasi awal dari chatbot berdasarkan teks keluhan, bukan diagnosis final. Teknisi tetap menjadi konfirmasi final."
  },
  "needs_follow_up": false,
  "follow_up_question": null,
  "pembuka": "Saya paham — internet yang lambat itu bikin semua jadi serba nunggu.",
  "model_version": "random_forest_v1",
  "disclaimer": "Ini adalah klasifikasi awal dari chatbot berdasarkan teks keluhan, bukan diagnosis final. Teknisi tetap menjadi konfirmasi final."
}
```

#### Field `pembuka` — jawaban bot yang tidak template (2026-12-10)

IRFAN mengeluh jawaban bot terasa "template banget": kalimat
pembukanya selalu sama persis setiap kali. Perbaikannya (tanpa LLM,
tanpa mengubah isi panduan Tahap 1):

- `response_generator.py` punya 3 varian kalimat pembuka per kelas
  (`PEMBUKA`), nada santai seperti CS sungguhan — hanya empati dan
  pembingkaian, tanpa klaim penyebab dan tanpa saran teknis baru.
- Varian dipilih **deterministik** dari teks keluhan (SHA-256 dari
  teks yang dinormalisasi), jadi keluhan yang sama selalu mendapat
  pembuka yang sama.
- Aplikasi Flutter memakai `pembuka` sebagai kalimat pertama pesan
  bot, disusul info kelas + keyakinan yang bahasanya menyesuaikan
  tingkat keyakinan (≥0,7 / 0,5–0,7 / <0,5). Kalau API lama tidak
  punya field ini, aplikasi memakai kalimat lama sebagai fallback.
- Isi langkah panduan (`guidance`), `disclaimer`, dan field lain
  tidak berubah.

Hasil uji (uvicorn lokal + curl, 2026-12-10):

| Uji | Hasil |
|---|---|
| `POST /predict` 3x "wifi lemot banget buat nonton youtube" | 3x pembuka sama: "Saya paham — internet yang lambat itu bikin semua jadi serba nunggu." |
| `POST /predict` 3 keluhan beda, kelas INTERNET_LAMBAT | 2 varian muncul ("...bikin kesal ya." dan "Saya paham — ... serba nunggu.") |
| `POST /predict` "internet mati total tidak bisa browsing" | NO_INTERNET, pembuka "Duh, lagi butuh-butuhnya malah tidak ada internet sama sekali ya."; semua field lama tetap ada |

**Pembuka netral saat keyakinan rendah (2026-12-10, setelah IRFAN bilang "ga nyambung"):** keluhan "perangkat saya sudah usang apakah bisa diperbarui" terklasifikasi NO_INTERNET dengan keyakinan 0,41, tapi pembuka kelasnya berbunyi "kalau internet tiba-tiba mati itu memang mengganggu banget" — padahal pengguna tidak pernah bilang internetnya mati. Penyebab: pembuka per kelas selalu mengasumsikan gejala kelasnya, walau keyakinan rendah. Perbaikan: `pick_pembuka()` sekarang menerima `confidence`; kalau < 0,50 (ambang yang sama dengan follow-up), dipakai `PEMBUKA_RENDAH` — 3 varian netral yang tidak mengasumsikan gejala apa pun ("Baik, saya catat dulu keluhannya ya — biar saya pahami situasinya.", dst.). Uji: keluhan yang sama → pembuka netral, kelas tetap NO_INTERNET 0,41 + `needs_follow_up: true`; "wifi lemot..." → tetap pembuka kelas INTERNET_LAMBAT 0,78. **KOREKSI dari Tahap 5:** tampilan "NO_INTERNET 0,41" itu ternyata salah label — model v1 sebenarnya menebak GANGGUAN_PERANGKAT 0,41 (kelas yang benar), tapi backend menukar label NO_INTERNET ↔ GANGGUAN (lihat "Bug label tertukar" di bawah). Jadi "ga nyambung"-nya sebagian disebabkan bug label, bukan cuma pembuka.

#### Model v2 — Tahap 5 (2026-12-10)

Backend sekarang memakai `random_forest_v2.pkl` (`MODEL_VERSION = "random_forest_v2"`), 13 fitur keyword (7 v1 + 6 baru: `f_device_old`, `f_device_replace`, `f_device_broken`, `f_no_signal`, `f_buffering`, `f_power`). Detail lengkap: `docs/TAHAP-5-training-ulang.md`. Ringkasnya: akurasi test 0,5894 → **0,6667**, macro F1 0,4817 → 0,4892, weighted F1 0,6835 → 0,7134 (split sama, random_state=42). Uji 9 keluhan natural: 7/9 kelas benar (v1: 6/9); "modem usang" → GANGGUAN_PERANGKAT 0,32 + pembuka netral. TF-IDF+RF dicoba sebagai pembanding (akurasi test 0,87) tapi **tidak dipakai** — di keluhan natural 8/9 ditebak NO_INTERNET (train/serve skew: teks tiket ≠ keluhan pelanggan).

**Bug label tertukar (ditemukan & diperbaiki Tahap 5):** `predict_proba` sklearn mengembalikan kolom dalam urutan `model.classes_` (alfabetis), sedangkan bundle v1 menyimpan `classes` dalam urutan lain — `ModelStore.predict` memasangkannya dengan `zip` sehingga probabilitas NO_INTERNET dan GANGGUAN_PERANGKAT tertukar di semua respons `/predict` v1. Sekarang urutan kelas diambil dari `model.classes_` (sumber kebenaran tunggal) dan bundle v1/v2 disimpan dengan urutan itu. Metrik Tahap 4 tidak kena bug ini (dihitung dari `predict()` langsung).

Dokumentasi OpenAPI otomatis (Swagger UI): `GET /docs`.

### GET /customer/{service_no}

Lookup pelanggan Cideng berdasarkan nomor internet 12 digit.
Input dinormalisasi dulu (spasi dan strip `-` dihapus), lalu harus
12 digit angka — kalau bukan, **HTTP 422** dengan pesan yang
menyebutkan format yang benar. Kalau nomor tidak ada di data,
**HTTP 404** dengan pesan ramah (bukan error mentah).

```bash
curl http://127.0.0.1:8000/customer/121510200034
```

```json
{
  "service_no": "121510200034",
  "customer_name": "SUN NJAP",
  "alamat": "JEMBATAN BESI 8 JAKARTA BARAT. 11320",
  "sektor": "SEKTOR 3",
  "sektor_number": 3,
  "nama_teknisi": "AEP SAEPULLAH",
  "teknisi": {"nama": "AEP SAEFUL", "sektor": 3, "no_telp": "085124442427"},
  "sn_ont": "ZTEGDD2257FA"
}
```

Aturan yang dijaga endpoint ini:

- `sn_ont` adalah SN ONT **asli dari master data** (baris terakhir
  pelanggan), bukan simulasi — coverage 63,6% dari 4.809 entri
  lookup. `null` kalau tidak tercatat di data. Lihat
  "SN ONT dan ODP — temuan dari data" di bawah.
- `customer_name` dikembalikan `null` kalau nama di data adalah
  `"N"` (placeholder) atau kosong — aplikasi menampilkan alamat
  sebagai identitas, bukan `"N"`.
- `nama_teknisi` adalah teknisi dari **tiket terakhir** pelanggan,
  bukan teknisi tetap. `teknisi` adalah hasil pencocokan nama itu
  ke roster Oktober 2026 (dengan alias varian ejaan: AEP SAEPULLAH
  → AEP SAEFUL, USUP SUPRIADI → USUP SUFRIADI, AH.IRFANGI →
  AH IRFANGI). Kalau nama tidak ada di roster, `teknisi` = `null`
  dan aplikasi menampilkan "Teknisi akan ditentukan oleh tim
  Cideng" — tidak ditebak dari sektor lain.
- NIK tidak pernah dikembalikan (tidak ada di file data).
- Nomor internet, alamat, dan nama **tidak dipakai sebagai fitur
  model** — Random Forest hanya membaca teks keluhan di `/predict`.

### Paket internet pelanggan (SIMULASI)

Master data **tidak punya kolom paket/kecepatan** — kolom
`KODE PRODUK` hanya terisi 1 dari 20.650 baris, dan nilainya pun
bukan kecepatan. Jadi paket adalah data dummy yang diturunkan
secara deterministik dari nomor internet (hash SHA-256, lihat
`app/data/paket.py`): nomor yang sama selalu mendapat paket yang
sama. Tier yang tersedia: 30 / 50 / 100 / 200 / 300 / 500 Mbps
(50 dan 100 Mbps paling umum). Angka "maksimal perangkat" adalah
perkiraan praktis (rule of thumb), bukan spesifikasi resmi dan
bukan batas keras.

Paket dikembalikan di tiga tempat, selalu dengan `sumber` =
`"SIMULASI"` dan aplikasi wajib menampilkan label itu:

- `GET /customer/{no}` — field `paket` (dipakai kartu data
  pelanggan di aplikasi: "Paket internet 100 Mbps (SIMULASI)" +
  "Maks. ±12 perangkat").
- `GET /system-status/{no}` — field `paket`.
- `POST /predict` — kirim `service_no` (opsional) di request;
  respons menyertakan `paket`, dan kalau kelasnya
  `INTERNET_LAMBAT`, satu langkah panduan disisipkan setelah
  langkah pertama: *"Paket Anda 100 Mbps — idealnya dipakai
  maksimal sekitar 12 perangkat. Kalau perangkat yang nyambung
  sudah lebih dari itu, wajar kalau terasa lambat."* Kelas lain
  tidak mendapat langkah paket. Tanpa `service_no`, respons
  tetap seperti dulu (`paket: null`, 4 langkah) — backward
  compatible. Paket **tidak dipakai sebagai fitur model**.

Contoh nomor yang tidak ketemu atau formatnya salah:

```bash
curl http://127.0.0.1:8000/customer/129999999999
# HTTP 404: {"detail": "Nomor tidak ditemukan di data Cideng. Periksa
#   kembali 12 digit nomor internet Anda, atau lanjutkan dengan
#   alamat yang diketik manual."}

curl http://127.0.0.1:8000/customer/216313288
# HTTP 422: {"detail": "Nomor internet harus 12 digit angka. Masukkan
#   nomor internet 12 digit (contoh: 122510224324), bukan nomor telepon."}
```

### GET /technicians

Roster teknisi Cideng (Oktober 2026, 28 teknisi, tanpa NIK).
Parameter `sector` opsional (1, 2, atau 3); tanpa parameter
mengembalikan semua teknisi. Sektor di luar 1–3 → **HTTP 422**.

```bash
curl 'http://127.0.0.1:8000/technicians?sector=1'
# 9 teknisi, mis. {"nama": "ANDRI PRIATNA", "sektor": 1,
#   "no_telp": "08998032210"}
```

### GET /system-status/{service_no}

Status sistem — **DATA DUMMY (SIMULASI)**, bukan pengukuran
jaringan nyata. IRFAN tidak boleh mengakses sistem jaringan/
assurance asli (larangan perusahaan; akses asli butuh VPN
GlobalProtect yang harus aktif terus), jadi endpoint ini
mengembalikan nilai contoh yang diturunkan secara deterministik
dari nomor internet (hash SHA-256): nomor yang sama selalu
mendapat nilai yang sama. Halaman web dummy `GET /dummy-dashboard`
menampilkan data yang sama untuk beberapa nomor contoh.

```bash
curl http://127.0.0.1:8000/system-status/121510200034
```

```json
{
  "service_no": "121510200034",
  "label": "SIMULASI",
  "status_jalur": "Normal",
  "odp_terdekat": null,
  "redaman_dbm": -20.1,
  "sinkronisasi_terakhir": "2026-12-10T04:51+00:00",
  "sinkronisasi_menit_lalu": 23,
  "simulated_at": "2026-12-10T05:14:06+00:00",
  "pelanggan_ditemukan": true,
  "sn_ont": "ZTEGDD2257FA",
  "catatan": "SIMULASI — data contoh untuk demo, bukan pengukuran jaringan nyata. ..."
}
```

Aturan yang dijaga:

- `label` selalu `"SIMULASI"` dan `catatan` selalu menjelaskan
  bahwa ini data contoh — aplikasi WAJIB menampilkan label itu.
- `status_jalur` `"Normal"` (70% nomor) atau `"Terganggu"` (30%),
  redaman -27,0..-15,1 dBm (lebih buruk saat Terganggu),
  sinkronisasi terakhir 5–55 menit lalu.
- `odp_terdekat` selalu `null` ("Tidak tercatat di data"): dataset
  yang dipakai tidak punya data ODP — nilainya tidak dikarang.
- `sn_ont` adalah **pengecualian**: SN ONT asli dari master data
  (bukan simulasi) — lihat "SN ONT dan ODP — temuan dari data".
  Aplikasi menampilkannya dengan label "dari data master",
  terpisah dari badge SIMULASI.
- Nomor yang tidak ada di lookup tetap mendapat hasil dummy
  (karena nilainya simulasi), tapi `pelanggan_ditemukan: false`.
- Nomor bukan 12 digit → **HTTP 422** (aturan yang sama dengan
  `/customer`).
- Nilai dummy **tidak pernah** dipakai sebagai fitur model.

### GET /dummy-dashboard

Halaman web dummy (HTML statis, tanpa JavaScript) yang menampilkan
tabel status simulasi untuk 7 nomor contoh + kolom pencarian
`?no=<12 digit>` untuk mengecek satu nomor saat demo. Buka di
browser: `http://127.0.0.1:8000/dummy-dashboard`. Banner besar di
atas halaman menulis "SIMULASI — bukan sistem jaringan nyata",
dan ada penjelasan bahwa aplikasi Flutter membaca data yang sama
lewat `GET /system-status/{service_no}`.

Arsitektur ini sengaja dibuat supaya nanti tinggal mengganti
endpoint dummy ini dengan endpoint sistem asli (kontrak respons
sama) begitu ada otorisasi perusahaan dan GlobalProtect — tanpa
mengubah aplikasi. Tidak ada klaim bahwa data di halaman ini
adalah pengukuran jaringan nyata.

Halaman yang sama juga memuat **Panel Teknisi — Daftar Laporan
(Simulasi Demo)**: daftar tiket yang ada (paling baru dulu) dengan
tombol "Majukan" per tiket. Panel ini memerankan teknisi saat demo
— tombolnya memajukan status tiket satu langkah (POST
`/dummy-dashboard/advance`, redirect kembali ke dashboard).
Ditulis jelas di halaman bahwa ini panel simulasi untuk demo,
bukan aplikasi teknisi asli. Pelanggan melihat perubahan yang sama
di aplikasi lewat tombol refresh di layar Lacak Laporan. Kalau
status tiket sudah SELESAI, tombol "Majukan" tidak ditawarkan —
tulisannya "Menunggu konfirmasi pelanggan", karena konfirmasi
hanya boleh dilakukan pelanggan dari aplikasi (lihat
`PATCH /tickets/{id}/confirm`).

Di bawah tiap tiket ada **kotak chat** (teknisi membalas pesan
pelanggan dari sini) dan **kotak Dokumentasi Perangkat** (foto SN
ONT lama/baru + form unggah sebagai teknisi).

### SN ONT dan ODP — temuan dari data (2026-12-10)

IRFAN meminta tulisan ODP disesuaikan dengan data. Hasil
pengecekan master data (`MASTER_DATA_0_sh3m.xlsx`, sheet "REKAP
HARIAN NEW"):

- **Master data TIDAK punya kolom ODP.** Kolom `TERITORY NEAR
  END` / `TERITORY FAR END` hampir kosong; `IMPACTED SITE` hanya
  berisi "Jumlah Site:1". Jadi ODP **tidak pernah diisi** di mana
  pun — aplikasi dan dashboard menulis "Tidak tercatat di data",
  jangan dikarang.
- **Yang ADA adalah SN ONT** (kolom `SN ONT`, contoh
  `ZTEGCBDA8F3F`, `FHTT946DFAF8`). Lookup dibangun ulang
  2026-12-10 dengan field baru `sn_ont` (dari baris terakhir
  pelanggan): coverage **63,6%** dari 4.809 entri (3.058 nomor).
  Total entri lookup tetap 4.809; field lain tidak berubah.
  `sn_ont` dikembalikan di `GET /customer/{no}` dan
  `GET /system-status/{no}` — keduanya data asli dari master data,
  bukan simulasi. Aplikasi menampilkan SN ONT di panel Pemeriksaan
  Sistem dengan label "dari data master".

### Tiket laporan (pelacakan progres)

Penyimpanan file JSON (`backend/app/data/tickets.json`), BUKAN
MySQL — itu langkah terpisah nanti. Ticket ID berformat
`IND-YYYYMMDD-XXXX`, berurutan per hari (mis. `IND-20261210-0001`).
Status wajib berurutan dan tidak boleh lompat:

`DITERIMA → DITUGASKAN → DALAM_PERJALANAN → TIBA_DI_LOKASI → SELESAI → TERKONFIRMASI`

`TERKONFIRMASI` adalah status final, hanya lewat konfirmasi
pelanggan setelah `SELESAI` (lihat `PATCH /tickets/{id}/confirm`
di bawah). Kalau pelanggan menjawab gangguan belum teratasi,
status kembali ke `DALAM_PERJALANAN` + pesan otomatis di chat.

Setiap perubahan status dicatat ke `riwayat` dengan stempel waktu.
Tiket berisi service_no, nama, alamat, sektor, kelas gangguan +
confidence, teknisi (atau null), status, riwayat, dan waktu dibuat.
Tidak ada NIK atau data sensitif lain.

#### POST /tickets

Buat tiket dari laporan di aplikasi (status awal `DITERIMA`).
Body: `service_no` (12 digit, wajib), `alamat` (wajib),
`kelas` (wajib, salah satu dari 4 kelas model), `confidence`
(opsional, 0–1), `customer_name`, `sektor_number`,
`teknisi_nama` + `teknisi_no_telp` (opsional — kalau nama teknisi
tidak ada di roster dan tidak ada nomor teleponnya, tiket dibuat
tanpa teknisi, jangan dikarang).

```bash
curl -X POST http://127.0.0.1:8000/tickets \
  -H 'Content-Type: application/json' \
  -d '{"service_no":"121510200034","customer_name":"SUN NJAP",
       "alamat":"JEMBATAN BESI 8 JAKARTA BARAT. 11320",
       "kelas":"NO_INTERNET","confidence":0.92,
       "teknisi_nama":"AEP SAEFUL","teknisi_no_telp":"085124442427",
       "sektor_number":3}'
# HTTP 201: {"ticket_id":"IND-20261210-0001","service_no":"121510200034",
#   "customer_name":"SUN NJAP","alamat":"JEMBATAN BESI 8 ...",
#   "sektor":3,"kelas":"NO_INTERNET","confidence":0.92,
#   "teknisi":{"nama":"AEP SAEFUL","sektor":3,"no_telp":"085124442427"},
#   "status":"DITERIMA",
#   "riwayat":[{"status":"DITERIMA","waktu":"2026-12-10T05:35:23+00:00"}],
#   "dibuat_pada":"2026-12-10T05:35:23+00:00"}
```

Nomor bukan 12 digit → 422; kelas di luar 4 kelas model → 422;
alamat kosong → 422.

#### GET /tickets/{ticket_id}

Detail tiket + riwayat status. Nomor tiket tidak ketemu → 404
("Laporan tidak ditemukan...").

```bash
curl http://127.0.0.1:8000/tickets/IND-20261210-0001
```

#### GET /tickets?service_no=...

Daftar tiket satu pelanggan, paling baru dulu (untuk "Lacak
Laporan"). Nomor bukan 12 digit → 422. Tiket yang sudah ditutup
teknisi membawa field `penutupan` (gangguan aktual, penyebab,
tindakan, ditutup oleh, waktu selesai) — inilah sumber kartu
"Riwayat perbaikan sebelumnya" di aplikasi (langkah 1 + Lacak
Laporan); tiket yang masih berjalan punya `penutupan: null`.

```bash
curl "http://127.0.0.1:8000/tickets?service_no=121510200034"
# 2 tiket: ["IND-20261210-0001", "IND-20261210-0002"]
```

#### PATCH /tickets/{ticket_id}/status

Pindah ke status berikutnya. Body: `{"status": "DITUGASKAN"}`.
Status di luar daftar → 422; lompat status (mis. DITERIMA
langsung SELESAI) → 422 dengan pesan status saat ini dan bahwa
hanya satu langkah berikutnya yang diizinkan; tiket tidak ada →
404.

```bash
curl -X PATCH http://127.0.0.1:8000/tickets/IND-20261210-0001/status \
  -H 'Content-Type: application/json' -d '{"status":"DITUGASKAN"}'
# HTTP 200: {..., "status":"DITUGASKAN",
#   "riwayat":[{"status":"DITERIMA",...},{"status":"DITUGASKAN",...}]}
```

#### PATCH /tickets/{ticket_id}/close (penutupan teknisi + riwayat)

Teknisi menutup tiket setelah selesai bekerja di lapangan. Hanya
boleh saat status `TIBA_DI_LOKASI` (status tetap berurutan);
status pindah ke `SELESAI` dan penutupan tercatat. Body:

- `gangguan_aktual`: kelas yang sama dengan model (`NO_INTERNET`,
  `INTERNET_LAMBAT`, `KONEKSI_TIDAK_STABIL`,
  `GANGGUAN_PERANGKAT`) atau `LAINNYA`.
- `penyebab`: bahasa awam, mis. "Kabel putus digigit tikus"
  (maks 200 karakter).
- `tindakan`: bahasa awam, mis. "Kabel diganti baru" atau
  "Direset dari sistem" (maks 200 karakter).
- `catatan_teknisi` (opsional): catatan internal teknisi, maks 500
  karakter — **tidak pernah dikembalikan API ke aplikasi
  pelanggan** (hanya dashboard web yang membacanya dari store).
- `ditutup_oleh`: nama teknisi yang menutup.

Penutupan HANYA untuk ditampilkan sebagai riwayat perbaikan
(pelanggan: kartu "Riwayat perbaikan sebelumnya" di langkah 1 +
" Hasil Perbaikan" di Lacak Laporan; teknisi: tabel "Riwayat
Penutupan" di dashboard web dummy) — **BUKAN fitur model**
(aturan anti-sirkular Tahap 3: penyebab akhir dan tindakan
teknisi dilarang jadi fitur training). Perbandingan tebakan model
(`kelas` + `confidence`) vs `gangguan_aktual` adalah data
evaluasi yang jujur. Form yang sama ada di dashboard web dummy
(`POST /dummy-dashboard/close`, pilihan cepat + kolom tulis
sendiri).

```bash
curl -X PATCH http://127.0.0.1:8000/tickets/IND-20261210-0001/close \
  -H 'Content-Type: application/json' \
  -d '{"gangguan_aktual":"NO_INTERNET","penyebab":"Kabel putus digigit tikus","tindakan":"Kabel diganti baru","ditutup_oleh":"AEP SAEFUL"}'
# HTTP 200: {..., "status":"SELESAI",
#   "penutupan":{"gangguan_aktual":"NO_INTERNET",
#     "penyebab":"Kabel putus digigit tikus","tindakan":"Kabel diganti baru",
#     "ditutup_oleh":"AEP SAEFUL","waktu_selesai":"2026-12-11T20:04:19+07:00"}}
```

Tiket tidak ada → 404; status bukan `TIBA_DI_LOKASI` → 422;
`gangguan_aktual` tidak dikenal / penyebab/tindakan/ditutup_oleh
kosong / teks melewati batas → 422.

#### PATCH /tickets/{ticket_id}/confirm (konfirmasi pelanggan)

Setelah status `SELESAI`, aplikasi menanyakan ke pelanggan
"Apakah gangguan sudah teratasi?" — jawaban dikirim ke endpoint
ini. Body: `{"teratasi": true | false}`.

- `{"teratasi": true}` → status `TERKONFIRMASI` (final, tiket
  tertutup).
- `{"teratasi": false}` → status kembali ke `DALAM_PERJALANAN`
  dan backend menambahkan pesan otomatis di chat tiket:
  "Pelanggan melaporkan gangguan belum teratasi, mohon tindak
  lanjut." — supaya teknisi menindaklanjuti. Tiket lalu bisa
  maju lagi (Tiba di Lokasi → Selesai → konfirmasi lagi).

Hanya boleh saat status `SELESAI`; kalau belum, **HTTP 422**.
Tiket tidak ada → 404.

```bash
curl -X PATCH http://127.0.0.1:8000/tickets/IND-20261210-0001/confirm \
  -H 'Content-Type: application/json' -d '{"teratasi": true}'
# HTTP 200: {..., "status":"TERKONFIRMASI",
#   "riwayat":[{...},{"status":"TERKONFIRMASI",...}]}
```

#### POST /tickets/{ticket_id}/messages

Kirim satu pesan chat di dalam aplikasi (pengganti WhatsApp —
nomor HP pelanggan dan teknisi tidak dipertukarkan, demi privasi).
Body: `{"pengirim": "pelanggan" | "teknisi", "teks": "..."}`.
Pesan disimpan di field `pesan` tiket itu di `tickets.json`
(urut waktu, dengan stempel waktu). Pesan teknisi dikirim dari
kotak chat di Panel Teknisi web dummy (`POST /dummy-dashboard/message`).

```bash
curl -X POST http://127.0.0.1:8000/tickets/IND-20261210-0001/messages \
  -H 'Content-Type: application/json' \
  -d '{"pengirim":"pelanggan","teks":"Halo, teknisinya sudah jalan?"}'
# HTTP 201: {"pengirim":"pelanggan","teks":"Halo, teknisinya sudah jalan?",
#   "waktu":"2026-12-10T12:40:00+07:00"}
```

Tiket tidak ada → 404; `pengirim` di luar "pelanggan"/"teknisi" → 422;
teks kosong → 422.

#### GET /tickets/{ticket_id}/messages

Daftar pesan satu tiket, urut waktu. Aplikasi Flutter memakai
endpoint ini dengan polling tiap 5 detik (tidak ada WebSocket).
Tiket tidak ada → 404.

```bash
curl http://127.0.0.1:8000/tickets/IND-20261210-0001/messages
# [{"pengirim":"pelanggan","teks":"Halo, teknisinya sudah jalan?",...},
#  {"pengirim":"teknisi","teks":"Sudah jalan, sekitar 15 menit lagi sampai.",...}]
```

#### POST /tickets/{ticket_id}/photos (foto dokumentasi perangkat)

Unggah foto SN ONT untuk penggantian modem. Multipart form:
`jenis` ("sn_lama" = SN ONT sebelum diganti, "sn_baru" = SN ONT
sesudah diganti), `file` (gambar JPG/PNG, maks 5 MB),
`sn_tertulis` (opsional — nomor SN yang diketik, supaya SN lama
vs baru bisa dibandingkan; modem yang diganti pasti SN-nya beda).
File disimpan lokal di server (`backend/app/data/photos/
{ticket_id}/`), bukan cloud. Metadata dicatat di field `foto`
tiket.

```bash
curl -X POST http://127.0.0.1:8000/tickets/IND-20261210-0001/photos \
  -F 'jenis=sn_lama' -F 'sn_tertulis=ZTEGDD2257FA' -F 'file=@foto-sn-lama.jpg'
# HTTP 201: {"jenis":"sn_lama","nama_file":"sn_lama_20261210140000_foto-sn-lama.jpg",
#   "sn_tertulis":"ZTEGDD2257FA","waktu":"2026-12-10T14:00:00+07:00",
#   "url":"/tickets/IND-20261210-0001/photos/sn_lama_20261210140000_foto-sn-lama.jpg"}
```

Tiket tidak ada → 404; `jenis` di luar "sn_lama"/"sn_baru" → 422;
file bukan gambar → 422; ukuran > 5 MB → 422.

#### GET /tickets/{ticket_id}/photos

Daftar metadata foto satu tiket (urut waktu). Tiket tidak ada →
404. File-nya sendiri disajikan di
`GET /tickets/{ticket_id}/photos/{nama_file}` (200 + gambar;
nama file tidak ada → 404). Foto bisa diunggah pelanggan (dari
seksi "Dokumentasi Perangkat" di layar Lacak Laporan aplikasi)
maupun teknisi (dari form unggah di Panel Teknisi web dummy,
`POST /dummy-dashboard/photo`).

```bash
curl http://127.0.0.1:8000/tickets/IND-20261210-0001/photos
# [{"jenis":"sn_lama","nama_file":"sn_lama_...jpg","sn_tertulis":"ZTEGDD2257FA",...},
#  {"jenis":"sn_baru","nama_file":"sn_baru_...jpg","sn_tertulis":"ZTEGABC12345",...}]
```

### Validasi input

`summary` kosong (`""`), hanya spasi (`"   "`), bukan string
(`123`), atau field tidak ada — semuanya ditolak dengan **HTTP 422**
(Pydantic validation error).

## Aturan fitur (Tahap 3, dipakai ulang persis)

Teks dinormalisasi jadi huruf kecil, lalu 7 fitur keyword biner:

| Fitur | Kata kunci (regex) |
|---|---|
| `f_no_internet` | mati total \| tidak bisa \| tidak ada internet \| no internet \| mati |
| `f_slow` | lambat \| lemot \| loading |
| `f_unstable` | putus \| intermitten \| kadang |
| `f_device` | modem \| ont \| router \| stb \| perangkat |
| `f_los` | los (kata utuh) |
| `f_cable_physical` | kabel \| odp \| odc \| fisik |
| `f_voice_issue` | telepon \| nada \| voice |

Label TIDAK pernah dipakai sebagai fitur (label hanya dari SYMPTOM
saat training). Kolom leakage (CAUSE, RESOLUTION, SOLUTION, ONU RX,
REDAMAN, dsb.) dan kolom PII tidak pernah dibaca.

## Flag `needs_follow_up`

`needs_follow_up = true` kalau `confidence < 0,50` ATAU tidak ada
fitur sama sekali yang terdeteksi. Ambang 0,50 dipilih dari
distribusi max-probability model v1 pada dataset latih (n=2.265):
median 0,747, tapi 47,3% baris berada di bawah 0,50; baris tanpa
fitur (267 baris, 11,8%) punya median max-probability 0,372. Kalau
flag ini true, response menyertakan `follow_up_question` yang
meminta detail tambahan — jawaban tidak dipaksakan.

## Hasil uji (2026-12-10, server lokal port 8000)

Server dijalankan dengan venv, model dimuat sekali saat startup.
`GET /health` mengembalikan HTTP 200 dalam 0,065 detik.

| # | Keluhan (summary) | Fitur terdeteksi | Prediksi | Confidence | needs_follow_up | Waktu |
|---|---|---|---|---|---|---|
| 1 | internet mati total tidak bisa browsing | f_no_internet | NO_INTERNET | 0,4581 | ya | 0,266 dtk* |
| 2 | wifi lemot banget buat nonton youtube | f_slow, f_device | INTERNET_LAMBAT | 0,7777 | tidak | 0,069 dtk |
| 3 | internet putus nyambung terus | f_unstable | KONEKSI_TIDAK_STABIL | 0,4306 | ya | 0,038 dtk |
| 4 | lampu LOS di modem merah | f_device, f_los | GANGGUAN_PERANGKAT | 0,9235 | tidak | 0,059 dtk |

\* Request pertama (termasuk pemanasan); request berikutnya
0,038–0,069 detik. Prediksi deterministik: contoh 1 diulang dan
menghasilkan probabilitas yang persis sama.

Probabilitas lengkap per contoh:

- Contoh 1: NO_INTERNET 0,4581; INTERNET_LAMBAT 0,1507;
  KONEKSI_TIDAK_STABIL 0,2380; GANGGUAN_PERANGKAT 0,1532.
- Contoh 2: NO_INTERNET 0,0243; INTERNET_LAMBAT 0,7777;
  KONEKSI_TIDAK_STABIL 0,1912; GANGGUAN_PERANGKAT 0,0068.
- Contoh 3: NO_INTERNET 0,3175; INTERNET_LAMBAT 0,2411;
  KONEKSI_TIDAK_STABIL 0,4306; GANGGUAN_PERANGKAT 0,0108.
- Contoh 4: NO_INTERNET 0,0765; INTERNET_LAMBAT 0,0000;
  KONEKSI_TIDAK_STABIL 0,0000; GANGGUAN_PERANGKAT 0,9235.

Uji validasi input (semua HTTP 422): `summary` kosong, hanya spasi,
bukan string (`123`), dan field tidak ada.

## Hasil uji endpoint customer/teknisi (2026-12-10, server lokal port 8000)

| # | Request | Hasil |
|---|---|---|
| 1 | `GET /customer/121510200034` | 200 — SUN NJAP, Jembatan Besi 8, SEKTOR 3, teknisi AEP SAEFUL 085124442427 (alias AEP SAEPULLAH cocok ke roster) |
| 2 | `GET /customer/122510224324` | 200 — `customer_name: null` (nama `"N"` disembunyikan), alamat ada, sektor/teknisi `null` |
| 3 | `GET /customer/129999999999` | 404 — "Nomor tidak ditemukan di data Cideng..." |
| 4 | `GET /customer/216313288` | 422 — "Nomor internet harus 12 digit angka... bukan nomor telepon." |
| 5 | `GET /customer/1215 1020-0034` | 200 — normalisasi spasi/strip berhasil, hasil sama dengan #1 |
| 6 | `GET /technicians?sector=1` | 200 — 9 teknisi Sektor 1 |
| 7 | `GET /technicians` | 200 — 28 teknisi (Sektor 1: 9, Sektor 2: 9, Sektor 3: 10) |
| 8 | `GET /technicians?sector=9` | 422 — "Sektor harus 1, 2, atau 3." |
| 9 | Regresi `GET /health` + `POST /predict` | Tetap jalan — `POST /predict` "wifi lemot..." → INTERNET_LAMBAT 0,7777 (sama seperti sebelumnya) |
| 10 | `GET /system-status/121510200034` | 200 — label SIMULASI, status Normal, redaman -20,1 dBm, sinkronisasi 23 menit lalu, `pelanggan_ditemukan: true`, ODP `null`, `simulated_at` terisi |
| 11 | `GET /system-status/121510200034` (diulang) | 200 — nilai persis sama (deterministik; hanya `simulated_at` yang berubah) |
| 12 | `GET /system-status/129999999999` | 200 — tetap dummy (status Terganggu, redaman -25,8 dBm), `pelanggan_ditemukan: false` |
| 13 | `GET /system-status/216313288` | 422 — format nomor salah |
| 14 | `GET /dummy-dashboard` | 200 — HTML 5.493 byte, banner SIMULASI, 7 nomor contoh (termasuk SUN NJAP), `?no=121510200195` menambah baris, `?no=abc` menampilkan pesan format salah |
| 15 | Regresi `GET /customer/121510200034` + `POST /predict` "lampu LOS di modem merah" | Tetap jalan — GANGGUAN_PERANGKAT 0,9235 (sama seperti sebelumnya) |

## Hasil uji endpoint tiket (2026-12-10, server lokal port 8001)

| # | Request | Hasil |
|---|---|---|
| 1 | `POST /tickets` (121510200034, NO_INTERNET, teknisi AEP SAEFUL) | 201 — `IND-20261210-0001`, status DITERIMA, teknisi cocok ke roster (085124442427), riwayat 1 entri |
| 2 | `POST /tickets` (121510200034, INTERNET_LAMBAT, tanpa teknisi) | 201 — `IND-20261210-0002`, status DITERIMA, `teknisi: null` |
| 3 | `PATCH 0001 → DITUGASKAN → DALAM_PERJALANAN → TIBA_DI_LOKASI → SELESAI` | 200 tiap langkah; riwayat tumbuh 2 → 3 → 4 → 5 entri |
| 4 | `PATCH 0002 DITERIMA → SELESAI` (lompat) | 422 — "Status tidak boleh lompat. Status saat ini DITERIMA..." |
| 5 | `PATCH 0002 → BATAL` (status tidak dikenal) | 422 |
| 6 | `PATCH IND-20261210-9999 → DITUGASKAN` | 404 |
| 7 | `GET /tickets/IND-20261210-0001` | 200 — status SELESAI, riwayat lengkap 5 entri dengan stempel waktu |
| 8 | `GET /tickets?service_no=121510200034` | 200 — 2 tiket, paling baru dulu |
| 9 | `GET /tickets/IND-20261210-9999` | 404 |
| 10 | `POST /tickets` kelas `LAINNYA` | 422 — kelas harus salah satu dari 4 kelas model |
| 11 | `POST /tickets` nomor `216313288` (9 digit) | 422 — nomor internet harus 12 digit angka |
| 12 | `POST /dummy-dashboard/advance` (0002 → DITUGASKAN, form) | 303 redirect; `GET /tickets/IND-20261210-0002` sesudahnya: status DITUGASKAN |
| 13 | `GET /dummy-dashboard` | 200 — memuat seksi "Panel Teknisi", kedua nomor tiket, dan tombol "Majukan" |
| 14 | Regresi `POST /predict` "wifi lemot..." + `GET /customer/121510200034` | Tetap jalan — INTERNET_LAMBAT 0,7777; customer 200 |

Tiket uji (0001, 0002) dihapus dari `tickets.json` setelah pengujian
selesai, supaya penomoran di laptop IRFAN mulai dari 0001. File
`python-multipart` (0.0.34) ditambahkan ke `requirements.txt`
karena form di dashboard (`POST /dummy-dashboard/advance`) butuh
paket itu — tanpa itu server gagal start.

## Hasil uji endpoint pesan chat (2026-12-10, server lokal port 8001)

| # | Request | Hasil |
|---|---|---|
| 1 | `POST /tickets` (121510200034, NO_INTERNET, teknisi AEP SAEFUL) | 201 — `IND-20261210-0001`, status DITERIMA |
| 2 | `POST /tickets/IND-20261210-0001/messages` (pengirim pelanggan) | 201 — pesan tersimpan dengan stempel waktu |
| 3 | `POST /tickets/IND-20261210-0001/messages` (pengirim teknisi) | 201 |
| 4 | `GET /tickets/IND-20261210-0001/messages` | 200 — 2 pesan, urut waktu (pelanggan lalu teknisi) |
| 5 | `POST /tickets/IND-20261210-9999/messages` + `GET` yang sama | 404 — "Laporan tidak ditemukan" |
| 6 | `POST .../messages` pengirim `"admin"` | 422 — "Input should be 'pelanggan' or 'teknisi'" |
| 7 | `POST .../messages` teks `"   "` (kosong) | 422 — teks pesan tidak boleh kosong |
| 8 | `GET /dummy-dashboard` | 200 — memuat kotak chat per tiket + tombol "Kirim sebagai Teknisi" |
| 9 | `POST /dummy-dashboard/message` (form, sebagai teknisi) | 303 redirect; `GET .../messages` sesudahnya: 3 pesan, urut (pelanggan, teknisi, teknisi) |
| 10 | Regresi `GET /tickets/IND-20261210-0001` + `POST /predict` "wifi lemot..." | Tetap jalan — tiket 200; INTERNET_LAMBAT 0,7777 |

Selama pengujian ditemukan satu bug lama: `tickets.json` hasil reset
sebelumnya berisi `{"tickets": []}` (list, bukan dict) sehingga
`POST /tickets` gagal 500 (`TypeError: list indices must be...`).
`TicketStore.load()` sekarang bertahan kalau isi file bukan dict
(dianggap kosong), dan file reset ditulis sebagai `{"tickets": {}}`.
Tiket uji dihapus lagi setelah pengujian, penomoran mulai 0001.

Cakupan pencocokan teknisi (dihitung dari data, bukan dari tes
HTTP): dari 3.766 nomor yang punya nama_teknisi, 3.550 (94,3%)
cocok ke roster (termasuk 3 alias ejaan); 216 nomor (5,7%) tidak
cocok — nama teknisinya tidak ada di roster Oktober (mis. ARI
SYAMSURI, MURAT, SEASON CITY) dan endpoint mengembalikan
`teknisi: null` untuk nomor-nomor itu.

## Hasil uji konfirmasi pelanggan, SN ONT, dan foto (2026-12-10, server lokal port 8006)

| # | Request | Hasil |
|---|---|---|
| 1 | `GET /customer/121510200034` | 200 — `sn_ont: "ZTEGDD2257FA"` (data asli master data) |
| 2 | `GET /system-status/121510200034` | 200 — `sn_ont: "ZTEGDD2257FA"`, ODP `null`, label SIMULASI (nilai simulasi lain tetap sama) |
| 3 | `GET /dummy-dashboard` | 200 — kolom SN ONT tampil; ODP "Tidak tercatat di data" |
| 4 | `POST /tickets` (121510200034, NO_INTERNET, AEP SAEFUL) | 201 — `IND-20261210-0002`, DITERIMA |
| 5 | `PATCH 0002/confirm {"teratasi": true}` saat DITERIMA | 422 — konfirmasi hanya saat Selesai |
| 6 | `PATCH 0002 → DITUGASKAN → DALAM_PERJALANAN → TIBA_DI_LOKASI → SELESAI` | 200 tiap langkah |
| 7 | `PATCH 0002/confirm {"teratasi": true}` saat SELESAI | 200 — `TERKONFIRMASI`, riwayat 6 entri |
| 8 | `PATCH 0002/confirm` lagi saat TERKONFIRMASI | 422 |
| 9 | `POST /tickets` (121510200034, INTERNET_LAMBAT) + maju ke SELESAI + `PATCH /confirm {"teratasi": false}` | 200 — status kembali `DALAM_PERJALANAN`; `GET .../messages` berisi pesan otomatis "Pelanggan melaporkan gangguan belum teratasi, mohon tindak lanjut." |
| 10 | `PATCH 0002 DITERIMA → SELESAI` (lompat, setelah kembali) | 422 |
| 11 | `PATCH 0003 → ... → SELESAI`, lalu `PATCH 0003/status {"status":"TERKONFIRMASI"}` | 200 — satu langkah dari SELESAI ke TERKONFIRMASI juga diizinkan |
| 12 | Dashboard saat ada tiket SELESAI | HTML memuat "Menunggu konfirmasi pelanggan" (tombol Majukan tidak ditawarkan) |
| 13 | `POST /tickets/0002/photos` (sn_lama, PNG, sn_tertulis ZTEGDD2257FA) | 201 — metadata + url `/tickets/.../photos/sn_lama_....png` |
| 14 | `POST /tickets/0002/photos` (sn_baru, PNG, sn_tertulis ZTEGABC12345) | 201 |
| 15 | `GET /tickets/0002/photos` | 200 — 2 foto, urut waktu |
| 16 | `GET /tickets/0002/photos/{nama_file}` | 200 — `Content-Type: image/png` |
| 17 | `POST .../photos` jenis `"sn_tengah"` | 422 |
| 18 | `POST .../photos` file `.txt` (bukan gambar) | 422 |
| 19 | `POST /tickets/IND-20261210-9999/photos` | 404 |
| 20 | `POST /dummy-dashboard/photo` (form, sn_baru) | 303 redirect; `GET .../photos` sesudahnya: 3 foto |
| 21 | Regresi `POST /predict` "wifi lemot..." + chat teknisi | Tetap jalan — INTERNET_LAMBAT 0,7777 + `pembuka`; pesan chat teknisi 201 |

Lookup dibangun ulang dengan `sn_ont` (skrip
`ml/notebooks/05-build-lookup-cideng.py` diperbarui): total entri
tetap 4.809; coverage `sn_ont` **63,6%** (3.058 entri); contoh
`ZTEGCBDA8F3F` dan `FHTT946DFAF8` terverifikasi ada di lookup.
Tiket uji (0001–0003) dihapus dari `tickets.json` dan foto uji
dihapus dari `backend/app/data/photos/` setelah pengujian —
penomoran mulai 0001 lagi di laptop IRFAN.

### Yang perlu dibaca jujur dari hasil uji

- Contoh 1 dan 3 benar kelasnya, tapi confidence rendah (0,46 dan
  0,43) sehingga API menandai butuh pertanyaan lanjutan — ini
  perilaku yang diinginkan, bukan bug.
- Contoh 4 diprediksi GANGGUAN_PERANGKAT dengan confidence 0,92.
  Itu konsisten dengan model (f_los adalah fitur terpenting,
  importance 0,3029; kombinasi f_device + f_los sangat mengarah ke
  kelas ini di data latih). TAPI secara keseluruhan kelas
  GANGGUAN_PERANGKAT adalah kelas terlemah model v1 (precision 0,11
  di data uji; 133 baris NO_INTERNET salah diklasifikasi ke kelas
  ini). Jadi confidence tinggi pada satu input ini tidak berarti
  kelas tersebut bisa diandalkan secara umum — keterbatasan ini
  tetap berlaku dan dicatat di laporan.
- Model v1 secara keseluruhan: accuracy 0,5894, macro F1 0,4817
  (test n=453, Tahap 4). API ini tidak memperbaiki angka itu; API
  hanya menyajikan model apa adanya ke aplikasi Flutter.

## Keterbatasan (jujur)

- Model v1 lemah, terutama kelas GANGGUAN_PERANGKAT (precision 0,11)
  dan KONEKSI_TIDAK_STABIL (F1 0,40). Perbaikan model adalah Tahap 5
  (masih ditahan, menunggu persetujuan).
- Belum ada MySQL. Riwayat laporan sudah ada, tapi disimpan di
  file JSON (`backend/app/data/tickets.json`), bukan database —
  MySQL adalah langkah terpisah nanti.
- Belum ada autentikasi.
- Belum ada Conversation Manager (manajemen state sesi dan
  pertanyaan lanjutan bertahap) — yang ada baru flag
  `needs_follow_up` + satu pertanyaan lanjutan generik di response.
  Alur multi-langkah (nomor internet → keluhan → lokasi → triase)
  dikelola di sisi aplikasi Flutter, bukan di backend.
- API ini hanya menerima satu teks keluhan per request (`summary`);
  belum ada endpoint chat multi-giliran. Endpoint laporan/tiket
  sudah ada (`POST /tickets`, `GET /tickets/{id}`,
  `PATCH /tickets/{id}/status`).
- **API tidak punya akses live ke sistem jaringan.** Tidak ada
  endpoint yang membaca status ODP/ONU/ODC real-time, dan tidak
  ada nilai jaringan yang dikembalikan. "Penanganan jarak jauh" di
  aplikasi adalah triase terpandu (panduan dari hasil klasifikasi +
  konfirmasi pelanggan), bukan pengecekan status jaringan live.
  Satu-satunya yang menyerupai pemeriksaan sistem adalah
  `GET /system-status` dan halaman `GET /dummy-dashboard`, dan itu
  **data dummy berlabel SIMULASI** (nilai contoh deterministik dari
  nomor internet). Integrasi ke sistem assurance asli butuh
  otorisasi perusahaan + VPN GlobalProtect yang aktif terus, dan
  sengaja tidak dilakukan di capstone ini. Arsitekturnya dibuat
  supaya nanti tinggal mengganti endpoint dummy dengan endpoint
  sistem asli (kontrak respons sama) tanpa mengubah aplikasi.
- Lookup pelanggan mentok data 8 Okt 2026; pelanggan pasang baru
  setelah itu tidak ketemu di `/customer` dan harus lanjut dengan
  alamat manual.
- Server ini dijalankan lokal (127.0.0.1:8000) untuk pengujian;
  belum di-deploy ke mana pun, dan Flutter belum dihubungkan.

## File yang dibuat/diubah

Dibuat:
- `backend/app/main.py` — FastAPI app, load model saat startup
- `backend/app/core/config.py` — jalur model, ambang keyakinan
- `backend/app/ml/model_loader.py` — load .pkl sekali, predict
- `backend/app/ml/schemas.py` — skema request/response
- `backend/app/chatbot/feature_extraction.py` — pakai ulang aturan Tahap 3
- `backend/app/chatbot/response_generator.py` — template panduan per kelas
  (Tahap 1 §4.5) + 3 varian kalimat pembuka per kelas (`PEMBUKA`,
  dipilih deterministik dari teks keluhan)
- `backend/app/api/v1/health.py` — GET /health
- `backend/app/api/v1/predict.py` — POST /predict
- `backend/app/api/v1/customer.py` — GET /customer/{service_no},
  GET /technicians
- `backend/app/api/v1/system_status.py` — GET /system-status/{service_no}
  (SIMULASI, data dummy)
- `backend/app/api/v1/dummy_dashboard.py` — GET /dummy-dashboard
  (halaman web dummy monitoring, SIMULASI) + Panel Teknisi
  (daftar tiket + tombol "Majukan", POST /dummy-dashboard/advance)
  + kotak chat per tiket (POST /dummy-dashboard/message,
  kirim sebagai teknisi) + kotak Dokumentasi Perangkat per tiket
  (foto SN ONT lama/baru, POST /dummy-dashboard/photo). Kalau tiket
  sudah SELESAI, tombol "Majukan" diganti tulisan "Menunggu
  konfirmasi pelanggan".
- `backend/app/api/v1/tickets.py` — POST /tickets,
  GET /tickets/{ticket_id}, GET /tickets?service_no=...,
  PATCH /tickets/{ticket_id}/status,
  PATCH /tickets/{ticket_id}/confirm (konfirmasi pelanggan),
  POST /tickets/{ticket_id}/messages,
  GET /tickets/{ticket_id}/messages,
  POST /tickets/{ticket_id}/photos, GET /tickets/{ticket_id}/photos,
  GET /tickets/{ticket_id}/photos/{nama_file}
- `backend/app/data/tickets_store.py` — penyimpanan tiket file
  JSON + aturan status berurutan (IND-YYYYMMDD-XXXX, 6 status
  sampai TERKONFIRMASI) + pesan chat per tiket (field `pesan`) +
  foto dokumentasi perangkat (field `foto`, file lokal di
  `backend/app/data/photos/`)
- `backend/app/data/tickets.json` — file tiket (kosong saat
  pengiriman; tiket uji dihapus setelah pengujian)
- `backend/app/data/store.py` — load lookup + roster sekali saat startup
- `backend/app/data/simulation.py` — nilai dummy deterministik
  untuk /system-status (hash nomor internet)
- `backend/app/data/lookup_cideng.json` — 4.809 pelanggan Cideng
  (dibangun dari master data, lihat docs/lookup-cideng.md) —
  ditambah field `sn_ont` (coverage 63,6%, data asli master data),
  total entri tetap 4.809
- `backend/app/data/technicians.json` — 28 teknisi roster Oktober
  2026, tanpa NIK (dibangun `ml/notebooks/06-build-technicians.py`)
- `backend/requirements.txt` — fastapi, uvicorn, scikit-learn, pandas, joblib
- `docs/BACKEND-API-fastapi.md` — file ini
- `docs/sektor-cideng.md` — area dominan per sektor (dari data alamat)

Diubah:
- `README.md` — satu baris status backend API (baris Tahap 1–4
  dan status Tahap 5 tidak diubah)
