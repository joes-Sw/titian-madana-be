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
  "filter_wilayah": ""
}
```

- `mode` : `manual` | `auto`
- `cron` : ekspresi cron 5 field `menit jam hari bulan hari_minggu`
- `timezone` : zona waktu, default `Asia/Jakarta`
- `tahun` : tahun anggaran yang di-scrape
- `tender` / `nontender` : jenis paket yang diambil
- `detail` : ambil halaman detail tiap paket (diperlukan bila `filter_wilayah` diisi)
- `limit` : batasi jumlah paket (`null` = tanpa batas)
- `filter_wilayah` : `""` (semua) atau `jawa` (hanya Pulau Jawa)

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
- Filter wilayah hanya memengaruhi **hasil scrape baru**; data non-Jawa yang
  sudah tersimpan tidak ikut terhapus.
