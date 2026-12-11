# Pembagian Alamat per Sektor — Cideng (INDICARE)

Analisis kata yang muncul di alamat pelanggan per sektor, dari
`backend/app/data/lookup_cideng.json` (4.809 nomor internet, data
master mentok 8 Okt 2026). Dibuat 2026-12-10.

## Cara menghitung

- Sektor diambil dari field `sektor` lookup ("SEKTOR 1/2/3"; B2B dan
  kosong tidak dihitung di sini).
- Alamat diubah ke huruf besar, tanda baca dan angka dibuang, lalu
  dihitung **jumlah nomor internet yang alamatnya mengandung kata
  tersebut** (satu nomor dihitung sekali per kata, walau katanya
  muncul dua kali di alamat yang sama, mis. "DURI SELATAN DURI
  SELATAN 5").
- Kata umum dibuang (JAKARTA, BARAT, PUSAT, RT, RW, NO, JL, dsb.).

## Hasil — area dominan per sektor

| Sektor | Nomor dgn alamat | Area dominan (jumlah nomor, % dari nomor beralamat di sektor itu) |
|---|---|---|
| 1 | 1.043 | Duri 439 (42%), Jembatan Lima 191 (18%), Sawah Lio 166 (16%), Kerendang 150 (14%), Duri Pulo 116 (11%) |
| 2 | 1.229 | Tanah Sereal 378 (31%), Krukut 187 (15%), Glodok 171 (14%), Keagungan 149 (12%), Taman Sari 82 (7%) |
| 3 | 1.347 | Jembatan Besi 527 (39%), Kali Anyar 247 (18%), Angke 294 (22%), Petojo 258 (19%), Cideng 134 (10%) |

Label singkat yang dipakai aplikasi saat sektor pelanggan ketemu:

- **Sektor 1 — area Duri, Jembatan Lima, Sawah Lio**
- **Sektor 2 — area Tanah Sereal, Krukut, Glodok**
- **Sektor 3 — area Jembatan Besi, Kali Anyar, Angke**

## Yang perlu dibaca jujur

- **Area tumpang tindih antar sektor, bukan batas wilayah yang tegas.**
  Contoh: kata DURI muncul di Sektor 1 (439 nomor), tapi juga di
  Sektor 2 (53) dan Sektor 3 (97). TAMBORA muncul di ketiga sektor
  (171 / 150 / 193). JEMBATAN BESI dominan di Sektor 3 (527) tapi
  ada juga 54 nomor di Sektor 2. Jadi label di atas artinya "area
  yang paling banyak muncul di sektor ini", bukan "area ini hanya
  ada di sektor ini". Aplikasi tidak boleh mengklaim batas wilayah
  dari pola ini.
- **Alamat di data mentah mengulang nama kelurahan** (mis. "DURI
  SELATAN DURI SELATAN 5"), jadi pasangan kata seperti "DURI DURI"
  adalah artefak penulisan alamat, bukan nama jalan.
- **Ada varian ejaan**: "KRENDANG" (73 nomor, Sektor 1) adalah
  varian tulis dari KERENDANG di data mentah; dihitung terpisah di
  atas, tapi keduanya merujuk ke area yang sama.
- **B2B (185 nomor) tidak dianalisis per area** — sektornya bukan
  1/2/3 dan alamatnya beragam.
- **Data mentok 8 Okt 2026** — pelanggan pasang baru setelah itu
  tidak ada di analisis ini.
