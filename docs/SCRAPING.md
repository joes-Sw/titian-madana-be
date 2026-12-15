# Scraping Berkala (Cron) & Scraping Manual

Dokumen ini menjelaskan cara mengatur scraping otomatis (berkala) dan manual.

## Ringkasan

| Mode | Perilaku |
|---|---|
| `manual` (**default**) | Tidak ada scraping otomatis. Scrape hanya berjalan saat dipicu lewat `POST /api/admin/scrape`. |
| `auto` | Scraper dijalankan berkala mengikuti jadwal yang dipilih (cron 5 field) dengan zona waktu yang ditentukan. |

Pengaturan disimpan di tabel `scrape_settings` sehingga **bertahan setelah
restart**. Perubahan lewat API langsung diterapkan tanpa restart.

## Endpoint

| Method | Path | Akses | Keterangan |
|---|---|---|---|
| `GET` | `/api/admin/scrape/settings` | semua role login | Lihat pengaturan + jadwal berikutnya |
| `PUT` | `/api/admin/scrape/settings` | superadmin, manager | Ubah pengaturan & jadwalkan ulang |
| `POST` | `/api/admin/scrape` | superadmin, manager | Scrape manual (memakai pengaturan bila parameter kosong) |
| `GET` | `/api/admin/scrape/runs` | semua role login | Riwayat scrape |

## Format pengaturan

```json
{
  "mode": "manual",
  "cron": "0 */6 * * *",
  "timezone": "Asia/Jakarta",
  "tahun": 2026,
  "tender": true,
  "nontender": true,
  "detail": true,
  "limit": null,
  "filter_wilayah": "",
  "tanggal_awal": null,
  "tanggal_akhir": null
}
```

- `mode` : `manual` | `auto`
- `cron` : ekspresi cron 5 field `menit jam hari bulan hari_minggu`
- `cron_human` : **(hanya baca)** penjelasan jadwal dalam bahasa Indonesia,
  mis. `Setiap 6 jam (00:00, 06:00, 12:00, 18:00 WIB)`
- `timezone` : zona waktu, default `Asia/Jakarta`
- `tahun` : tahun anggaran yang di-scrape
- `tender` / `nontender` : jenis paket yang diambil
- `detail` : ambil halaman detail tiap paket (diperlukan bila `filter_wilayah`
  atau rentang tanggal diisi)
- `limit` : batasi jumlah paket (`null` = tanpa batas)
- `filter_wilayah` : `""` (semua), `jawa` (seluruh Pulau Jawa),
  nama provinsi (mis. `jawa barat`, `jabar`, `diy`), atau nama kabupaten/kota
  (mis. `bandung`, `kota bandung`, `kabupaten bandung`). Nilai di luar 6
  provinsi Pulau Jawa ditolak `HTTP 422`.
- `tanggal_awal` / `tanggal_akhir` : rentang tanggal paket berformat
  `YYYY-MM-DD`, **inklusif**. `null` = tanpa batas. Dasar tanggal adalah
  **tanggal mulai pengumuman** paket; bila tidak tersedia, dipakai
  **tanggal pembuatan**. Nilai `tanggal_akhir` yang lebih awal daripada
  `tanggal_awal` ditolak `HTTP 422`.

### Jadwal ramah pengguna (tanpa menulis cron)

Cukup pilih `frekuensi` dan isi field pendukungnya. API membuat `cron`
otomatis, menyalakan `mode=auto`, dan mengembalikan `cron_human` sebagai
konfirmasi. Bila `mode` ditulis eksplisit, nilai itu yang dipakai.

| Kebutuhan | Body `PUT /api/admin/scrape/settings` | `cron` yang dibuat |
|---|---|---|
| Setiap 30 menit | `{"frekuensi": "menit", "setiap": 30}` | `*/30 * * * *` |
| Setiap 6 jam | `{"frekuensi": "jam", "setiap": 6}` | `0 */6 * * *` |
| Setiap hari pukul 01.00 | `{"frekuensi": "harian", "jam": "01:00"}` | `0 1 * * *` |
| Setiap Senin–Jumat pukul 09.00 | `{"frekuensi": "mingguan", "hari": "senin-jumat", "jam": "09:00"}` | `30 9 * * 1-5` |
| Tanggal 1 setiap bulan pukul 00.00 | `{"frekuensi": "bulanan", "tanggal": 1, "jam": "00:00"}` | `0 0 1 * *` |
| Cron sendiri | `{"frekuensi": "kustom", "cron": "15 7 * * 0"}` | `15 7 * * 0` |

Field pendukung:

- `frekuensi` : `menit`, `jam`, `harian`, `mingguan`, `bulanan`, atau `kustom`
- `setiap` : interval untuk `menit` (1-59) dan `jam` (1-23)
- `jam` : `HH:MM` (24 jam) untuk `harian`, `mingguan`, `bulanan`
- `hari` : `senin`..`minggu`, rentang (`senin-jumat`), atau angka 0-6
  (0 = Minggu) untuk `mingguan`
- `tanggal` : tanggal dalam bulan (1-31) untuk `bulanan`

Contoh lengkap — scraping otomatis tiap hari pukul 01.00 WIB hanya Pulau Jawa:

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"frekuensi": "harian", "jam": "01:00", "filter_wilayah": "jawa"}'
```

Respons memuat konfirmasi yang mudah dibaca:

```json
{
  "mode": "auto",
  "cron": "0 1 * * *",
  "cron_human": "Setiap hari pukul 01:00 WIB",
  "next_run_at": "2026-12-16T01:00:00+07:00",
  "scheduler_running": true
}
```

Bila field pendukung dikirim tanpa `frekuensi`, atau kombinasinya tidak
lengkap (mis. `harian` tanpa `jam`), API membalas `HTTP 422` dengan pesan
yang menjelaskan field yang kurang.

Cara lama tetap didukung: kirim `cron` langsung seperti contoh-contoh di
bawah.

### Filter rentang tanggal

Contoh: hanya mengambil paket dengan tanggal pengumuman **10 November 2026
sampai 25 Desember 2026**.

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"tanggal_awal": "2026-11-10", "tanggal_akhir": "2026-12-25"}'
```

Atau langsung pada scrape manual:

```bash
curl -X POST "http://127.0.0.1:8000/api/admin/scrape?tanggal_awal=2026-11-10&tanggal_akhir=2026-12-25" \
  -H "Authorization: Bearer <TOKEN>"
```

Catatan:

- `tahun` harus mencakup tahun paket yang dicari (default `2026`).
- Scraper tetap memindai seluruh daftar paket pada tahun tersebut, lalu
  melewati paket yang tanggalnya di luar rentang. Karena itu prosesnya lebih
  lambat daripada scrape biasa.
- Paket yang tanggal pengumuman maupun tanggal pembuatannya tidak terbaca
  akan dilewati (tidak disimpan) agar tidak salah masuk rentang.
- `detail=true` wajib untuk filter tanggal.
- Untuk kembali mengambil semua tanggal, kirim `null`:

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"tanggal_awal": null, "tanggal_akhir": null}'
```

### Tanggal pengumuman & sanggah

Kolom `tgl_mulai_pengumuman`, `tgl_selesai_pengumuman`, `tgl_mulai_sanggah`,
dan `tgl_selesai_sanggah` diambil dari halaman `/jadwal` SPSE.

| Jenis | `tgl_*_pengumuman` | `tgl_*_sanggah` |
|---|---|---|
| tender | tahap bernama **Pengumuman...** | tahap bernama **Masa Sanggah** |
| nontender | tahap **Upload Dokumen Penawaran** (tahap pertama) | tahap **Klarifikasi Teknis dan Negosiasi** |

Jadwal nontender (pengadaan langsung/penunjukan langsung) memang tidak punya
tahap "Pengumuman" maupun "Sanggah", sehingga dipakai tahap terdekat di atas.
Bila suatu saat jadwal nontender memuat tahap bernama pengumuman/sanggah,
nilai tahap tersebut yang dipakai.

Untuk melengkapi data lama yang tanggalnya masih kosong tanpa scrape ulang:

```powershell
# semua nontender yang tanggalnya belum lengkap
.\.venv\Scripts\python.exe -m scripts.backfill_jadwal --jenis nontender

# semua paket (tender + nontender), termasuk yang sudah terisi
.\.venv\Scripts\python.exe -m scripts.backfill_jadwal --jenis semua --semua

# paksa timpa tanggal lama (mis. jadwal berubah)
.\.venv\Scripts\python.exe -m scripts.backfill_jadwal --jenis nontender --timpa
```

### Tingkat filter wilayah

Filter wilayah bisa dipilih bertingkat, tetapi tetap dibatasi ke **6 provinsi
Pulau Jawa**:

| Nilai | Cakupan |
|---|---|
| `jawa` / `pulau jawa` | Seluruh Pulau Jawa (119 kabupaten/kota) |
| `dki jakarta` / `jakarta` / `dki` | DKI Jakarta (6 kota/kab. administrasi) |
| `jawa barat` / `jabar` | 27 kabupaten/kota |
| `jawa tengah` / `jateng` | 35 kabupaten/kota |
| `di yogyakarta` / `diy` / `jogja` | 5 kabupaten/kota |
| `jawa timur` / `jatim` | 38 kabupaten/kota |
| `banten` | 8 kabupaten/kota |
| `bandung` | Kabupaten **dan** Kota Bandung |
| `kota bandung` | Hanya Kota Bandung |
| `kabupaten bandung` | Hanya Kabupaten Bandung |

Nama wilayah dicocokkan dari bagian akhir `Lokasi Pekerjaan` di halaman detail
SPSE, yaitu teks sebelum penanda `(Kota)` / `(Kab.)`.

## Contoh perintah

### Melihat pengaturan

```bash
curl -H "Authorization: Bearer <TOKEN>" \
  http://127.0.0.1:8000/api/admin/scrape/settings
```

### Mengaktifkan scraping berkala setiap 30 menit

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"frekuensi": "menit", "setiap": 30}'
```

### Scraping otomatis hanya Pulau Jawa, tiap hari pukul 01.00 WIB

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"frekuensi": "harian", "jam": "01:00", "filter_wilayah": "jawa"}'
```

### Scraping otomatis hanya satu provinsi (mis. Jawa Barat)

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"frekuensi": "harian", "jam": "01:00", "filter_wilayah": "jawa barat"}'
```

### Cara lanjutan: cron sendiri

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"frekuensi": "kustom", "cron": "0 */6 * * *"}'
```

### Scraping manual hanya satu kabupaten/kota

```bash
curl -X POST "http://127.0.0.1:8000/api/admin/scrape?filter_wilayah=kota%20bandung" \
  -H "Authorization: Bearer <TOKEN>"
```

### Kembali ke mode manual

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"mode": "manual"}'
```

### Scrape manual sekarang

```bash
# memakai seluruh pengaturan user
curl -X POST http://127.0.0.1:8000/api/admin/scrape \
  -H "Authorization: Bearer <TOKEN>"

# atau override sebagian parameter
curl -X POST "http://127.0.0.1:8000/api/admin/scrape?tahun=2026&limit=10" \
  -H "Authorization: Bearer <TOKEN>"
```

## Contoh ekspresi cron

| Cron | Arti |
|---|---|
| `0 */6 * * *` | setiap 6 jam (menit ke-0) |
| `*/30 * * * *` | setiap 30 menit |
| `0 1 * * *` | setiap hari pukul 01.00 |
| `0 9 * * 1-5` | Senin–Jumat pukul 09.00 |

## Catatan

- **Default = manual**: aplikasi tidak melakukan scraping otomatis sampai
  `mode` diubah menjadi `auto`. Mengirim `frekuensi` (cara mudah) otomatis
  menyalakan `mode=auto`; kirim `"mode": "manual"` bila hanya ingin menyimpan
  jadwal tanpa menjalankannya.
- Saklar utama `SCHEDULER_ENABLED` (env) dapat mematikan auto-scrape
  sepenuhnya; scraping manual tetap berjalan.
- Cron divalidasi saat disimpan; ekspresi tidak valid ditolak `HTTP 422`.
- `cron_human` pada respons `GET/PUT` adalah penjelasan jadwal dalam bahasa
  Indonesia, berguna untuk ditampilkan langsung di UI.
- Filter wilayah dan rentang tanggal hanya memengaruhi **hasil scrape baru**;
  data di luar filter yang sudah tersimpan tidak ikut terhapus.
- Nilai `tanggal_awal`/`tanggal_akhir` yang tersimpan juga dipakai oleh
  **auto-scrape**. Kosongkan (`null`) bila ingin kembali mengambil semua
  tanggal.
- Scrape lewat CLI juga mendukung rentang tanggal:

  ```powershell
  .\.venv\Scripts\python.exe -m scripts.scrape --tahun 2026 `
      --dari 2026-11-10 --sampai 2026-12-25
  ```

## Troubleshooting: `500 database is locked`

Sebelumnya endpoint baca (mis. `GET /api/tenders`) bisa mengembalikan **500**
ketika proses scraping sedang menulis ke SQLite. Penyebabnya:

1. SQLite memakai journal mode `delete` sehingga penulis memblokir pembaca.
2. Scraper menahan transaksi tulis selama request HTTP ke SPSE (timeout 60
   detik per request, ditambah retry), jadi kunci bisa dipegang lama.

Perbaikan yang sudah diterapkan:

- Database SQLite otomatis memakai **WAL** (`journal_mode=WAL`),
  `busy_timeout=10 detik`, dan `synchronous=NORMAL` (lihat
  `app/db/session.py`). Dengan WAL, pembaca dan penulis tidak saling
  memblokir.
- Scraper menyelesaikan **semua request HTTP lebih dulu**, baru menulis ke
  database dalam satu fase singkat (`app/scraper/service.py`).
- Bila kunci tetap terjadi, API membalas **503** dengan pesan yang jelas,
  bukan 500.

Saat WAL aktif, SQLite membuat berkas pendamping `spse.db-wal` dan
`spse.db-shm`. Keduanya sudah diabaikan oleh `.gitignore`; jangan dihapus saat
aplikasi berjalan.

Regresi ini dijaga oleh `tests/test_sqlite_concurrency.py`.
