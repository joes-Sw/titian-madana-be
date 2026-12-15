# Scraping Berkala (Cron) & Scraping Manual

Dokumen ini menjelaskan cara mengatur scraping otomatis (berkala) dan manual.

## Ringkasan

| Mode | Perilaku |
|---|---|
| `manual` (**default**) | Tidak ada scraping otomatis. Scrape hanya berjalan saat dipicu lewat `POST /api/admin/scrape`. |
| `auto` | Scraper dijalankan berkala mengikuti ekspresi **cron** (5 field) dengan zona waktu yang ditentukan. |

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
  -d '{"mode": "auto", "cron": "*/30 * * * *"}'
```

### Scraping otomatis hanya Pulau Jawa, tiap hari pukul 01.00 WIB

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"mode": "auto", "cron": "0 1 * * *", "filter_wilayah": "jawa"}'
```

### Scraping otomatis hanya satu provinsi (mis. Jawa Barat)

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/scrape/settings \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"mode": "auto", "cron": "0 1 * * *", "filter_wilayah": "jawa barat"}'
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
  `mode` diubah menjadi `auto`.
- Saklar utama `SCHEDULER_ENABLED` (env) dapat mematikan auto-scrape
  sepenuhnya; scraping manual tetap berjalan.
- Cron divalidasi saat disimpan; ekspresi tidak valid ditolak `HTTP 422`.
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
