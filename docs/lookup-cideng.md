# Lookup Pelanggan Cideng — INDICARE

Tabel lookup nomor internet → nama, alamat, sektor, teknisi, untuk dipakai
aplikasi Flutter (SOP: pelanggan memasukkan nomor internet di awal).
Dibangun 2026-12-10 dari master data. Skrip pembangun:
`ml/notebooks/05-build-lookup-cideng.py` (bisa dijalankan ulang).

## File hasil

- `backend/app/data/lookup_cideng.json` — 1.010 KB, 4.809 entri.
- Struktur: `{ "meta": {...}, "customers": { "<service_no>": {
  "customer_name", "alamat", "sektor", "nama_teknisi", "sn_ont" } } }`
  (`sn_ont` ditambahkan 2026-12-10 — lihat "SN ONT dan ODP".)
- Kunci JSON adalah nomor internet (string 12 digit) — lookup di Flutter
  tinggal `customers[noInet]`, tanpa pencarian linear.

## Kolom kunci yang dipakai

**`SERVICE NO`** (kolom 30 sheet "REKAP HARIAN NEW"), dinormalisasi ke string
12 digit. Contoh: `122510224324`.

Kolom **`SERVICE NO;`** (kolom 93) **tidak** dipakai: isinya sama persis
dengan `SERVICE NO` ditambah akhiran `;` (cocok di 6.979 dari 6.983 baris
yang keduanya terisi; 4 baris selisih). Di 13.663 baris isinya hanya `;`
(karena `SERVICE NO`-nya kosong). Jadi itu kolom turunan hasil export,
bukan sumber independen.

## Cara membangun (aturan dedup)

1. Dari 20.650 baris sheet, ambil yang `SERVICE NO`-nya 12 digit angka:
   **6.067 baris → 4.816 nomor unik**.
2. Per nomor, ambil **baris terakhir** (REPORTED DATE paling baru; kalau
   seri, baris paling bawah di file). 3.811 nomor hanya punya 1 baris,
   818 punya 2 baris, 187 punya ≥3 baris (maks 11 baris).
3. Keluarkan nomor yang baris terakhirnya ber-workzone non-Cideng: **7 nomor**
   (KMY, GBI, KDY, JAG, TBE, CKG, CWA — masing-masing 1). Sisa **4.809 entri**.
4. WORKZONE kosong (11 nomor) **tetap dipakai** — alamat, sektor, dan
   teknisinya jelas Cideng (mis. Jembatan Lima, Tanah Sereal, Karang Anyar);
   hanya sel WORKZONE-nya yang tidak terisi.

## Jumlah entri & coverage

| Field | Terisi | % |
|---|---|---|
| customer_name | 4.773 / 4.809 | 99,3% |
| alamat | 4.344 / 4.809 | 90,3% |
| sektor | 4.007 / 4.809 | 83,3% |
| nama_teknisi | 3.766 / 4.809 | 78,3% |
| sn_ont | 3.058 / 4.809 | 63,6% |
| Lengkap semua field | 3.367 / 4.809 | 70,0% |

> "Lengkap semua field" di atas dihitung sebelum `sn_ont`
> ditambahkan (4 field lama). Dengan `sn_ont`, entri yang lengkap
> keenam field-nya lebih sedikit — lihat coverage per field di tabel.

Distribusi sektor (baris terakhir): SEKTOR 3: 1.482, SEKTOR 2: 1.192,
SEKTOR 1: 1.148, B2B: 185, kosong: 802.

## Contoh baris lengkap

| service_no | customer_name | alamat | sektor | nama_teknisi |
|---|---|---|---|---|
| 121510200034 | SUN NJAP | JEMBATAN BESI 8 JAKARTA BARAT. 11320 | SEKTOR 3 | AEP SAEPULLAH |
| 121510200130 | Tn EDY WIJAYA SIE | DURI SELATAN DURI SELATAN 5 6H 11270 | SEKTOR 2 | HERRI SUSANTO |
| 121510200195 | Tn YOGI WIJAYA | KERENDANG KERENDANG TENGAH 28 RT.10/0 11260 | SEKTOR 1 | ANDRI PRIATNA |
| 121510200232 | Tn SUPANDI | CLUSTER DISTRIK GAMBIR, Jl. Duri B Gang IX NO.21, RT.12 RW.04 Kel.Duri pulo Kec.Gambir | SEKTOR 1 | MAULANA RAHMAT |
| 121510200235 | Bu Ika | DURI SELATAN DURI SELATAN 5 16 11270 | SEKTOR 1 | BIMA SANTOSO |

Contoh nomor dari penugasan, `122510224324`, **ada** di lookup tapi datanya
minim: nama `N`, alamat `JAKARTA BARAT., KERENDANG, KERENDANG SELATAN, .,
RT/RW 005/007`, sektor dan teknisi kosong (satu-satunya baris 2025-01-03).

## Temuan jujur (jangan dianggap beres)

- **WORKZONE TIDAK semuanya CID.** Dari 20.650 baris: CID 9.328 (45,2%),
  kosong 11.313 (54,8% — sebagian besar baris filler kosong), plus 9 baris
  workzone lain. Di antara baris yang punya `SERVICE NO`, CID 6.961 dari
  6.987 (99,6%). Jadi klaim "semua baris Cideng" salah — yang benar:
  hampir semua *nomor internet* di file ini Cideng, kecuali 7 nomor di atas.
- **Master data mentok 8 Okt 2026.** REPORTED DATE baris terakhir paling
  baru 2026-10-08; 242 nomor terakhir tercatat 2025, 4.573 di 2026. Pelanggan
  pasang baru setelah 8 Okt 2026 **tidak ada** di lookup ini.
- **Nilai `SERVICE NO` yang bukan 12 digit (789 nilai unik, 920 baris)
  tidak masuk lookup**: kebanyakan nomor telepon 9 digit (mis. `216313288`,
  `944967347` — format telepon Jakarta), 10 digit (mis. `1210319582`), dan
  `NN` (16 baris, placeholder). Kalau pelanggan memasukkan nomor telepon
  sebagai "nomor internet", lookup akan gagal — aplikasi harus mengarahkan
  ke nomor internet 12 digit (biasanya diawali `122...`).
- **Teknisi berubah-ubah.** 435 nomor (11,2% dari 3.874 nomor yang pernah
  ada teknisinya) punya teknisi berbeda antar baris — wajar, karena tiap
  tiket bisa ditangani teknisi berbeda. Lookup memakai teknisi dari tiket
  terakhir, jadi ini **teknisi terakhir yang menangani**, bukan "teknisi
  tetap" pelanggan. Untuk tombol hubungi teknisi, ini yang dipakai, tapi
  harus ditulis begitu di aplikasi.
- **Nama `N` (66 entri).** Diduga placeholder, tapi dibiarkan apa adanya
  karena tidak bisa dipastikan — jangan ditampilkan mentah-mentah sebagai
  nama; aplikasi sebaiknya menampilkan alamat saja kalau namanya `N`.
- **SEKTOR harfiah (20 entri).** Nilai kolomnya cuma tertulis `SEKTOR`
  (header ketik sebagai nilai). Sudah dinormalisasi ke `null` di JSON.
- **36 entri tanpa nama pelanggan** (tapi 11 di antaranya tetap punya
  alamat + sektor + teknisi).
- **1 entri tanpa REPORTED DATE** (`122510206312`, satu-satunya barisnya
  tanggalnya kosong) — tetap masuk lookup karena tidak ada baris lain.

## SN ONT dan ODP (ditambahkan 2026-12-10)

- **SN ONT kini masuk lookup** sebagai field ke-6 (`sn_ont`), diambil
  dari kolom `SN ONT` pada baris terakhir pelanggan. Coverage **63,6%**
  (3.058 / 4.809 entri). Contoh: `121510200034` → `ZTEGDD2257FA`;
  `ZTEGCBDA8F3F` dan `FHTT946DFAF8` juga ada di lookup. Nilai diambil
  apa adanya dari data (hanya strip spasi) — tidak dibersihkan atau
  ditebak. SN ONT ini data ASLI dari master data, bukan simulasi, dan
  dikembalikan di `GET /customer/{no}` serta `GET /system-status/{no}`.
  Total entri lookup tetap 4.809; field lain tidak berubah.
- **ODP: master data TIDAK punya kolom ODP.** Kolom `TERITORY NEAR
  END` / `TERITORY FAR END` hampir kosong; `IMPACTED SITE` hanya
  berisi "Jumlah Site:1". Jadi ODP tidak pernah diisi di mana pun —
  aplikasi dan web dummy menulis "Tidak tercatat di data". Jangan
  mengarang nama ODP.

## Yang TIDAK ada di file output (sengaja)

NIK teknisi, CONTACT PHONE, CONTACT EMAIL, CUSTOMER ID, SERVICE ID,
CLID — tidak satu pun disertakan. JSON berisi 6 field (service_no
sebagai kunci + 5 field nilai, termasuk `sn_ont`). Nomor telepon teknisi untuk
tombol "hubungi teknisi" **bukan** dari master data ini — ambil dari
roster `DATA_NAKER_PT_API_2026_edit.xlsx` (dicocokkan lewat nama teknisi),
bukan dari file ini.

## Nomor tidak ketemu — bagaimana aplikasi harus menangani

Kasus yang mungkin terjadi dan penanganan yang disarankan:

1. **Nomor tidak ada di lookup** (pelanggan baru pasca-8 Okt 2026, salah
   ketik, atau nomor dari workzone lain): jangan menampilkan error mentah.
   Tampilkan pesan "Nomor tidak ditemukan di data Cideng" + minta pelanggan
   memeriksa 12 digitnya, lalu **tetap lanjut** ke pengaduan — minta alamat
   diketik manual. Klasifikasi gangguan (Random Forest) tidak butuh lookup,
   jadi chat klasifikasi harus tetap jalan.
2. **Nomor ketemu tapi sektor/teknisi kosong** (802 tanpa sektor, 1.043
   tanpa teknisi): tampilkan alamat + nama yang ada; untuk teknisi,
   tampilkan "Teknisi akan ditentukan oleh tim Cideng" dan JANGAN
   mengarang/menebak teknisi dari sektor lain. Kalau sektor ada tapi
   teknisi kosong, teknisi boleh diambil dari roster sektor (keputusan
   lanjutan, belum dibangun).
3. **Nomor ketemu tapi nama `N` / kosong**: tampilkan alamat sebagai
   identitas, jangan tampilkan `N` sebagai nama pelanggan.
4. **Input bukan 12 digit** (mis. 9 digit nomor telepon): beri tahu format
   yang benar — "Masukkan nomor internet 12 digit (contoh: 122510224324),
   bukan nomor telepon rumah."
5. **Normalisasi input**: hapus spasi dan strip `-` sebelum lookup; kunci
   JSON semuanya string 12 digit murni.

## Catatan teknis

- File asli `MASTER_DATA_0_sh3m.xlsx` **tidak diubah**. File itu gagal
  dibaca openpyxl karena bug autoFilter (sudah dikenal sejak Tahap 2);
  yang dibaca adalah salinan bersih di `/tmp/indicare-lookup/master-clean.xlsx`
  (autoFilter + calcChain dihapus, nilai sel tidak diubah).
- `SERVICE NO` di Excel bertipe campuran (angka dan teks, mis. `34-11201`);
  normalisasi: diubah ke string lalu di-strip. Hanya yang cocok pola
  `^\d{12}$` yang dipakai sebagai kunci.
