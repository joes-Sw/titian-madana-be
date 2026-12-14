"""Periksa data "kotor" yang bisa membuat API gagal (HTTP 500).

Jalankan pada database lokal masing-masing:

    .\\.venv\\Scripts\\python.exe -m scripts.check_data

Skrip ini mendeteksi nilai yang tidak sesuai tipe kolom, mis. angka tersimpan
sebagai teks (``"Rp 1.234.567"``), tanggal non-ISO, atau ID berupa angka --
biasanya berasal dari import Excel/CSV lama.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.coerce import to_datetime_or_none, to_float_or_none  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402

TEXT_FIELDS = {
    "tenders": [
        "id",
        "jenis_paket",
        "judul",
        "instansi",
        "satuan_kerja",
        "jenis_pengadaan",
        "tahun_anggaran",
        "kode_rup",
        "versi_spse",
        "status_tahap",
        "url",
    ],
    "pemenang": ["nama_penyedia", "alamat", "npwp"],
    "sppj_kontrak": ["nama_penyedia", "alamat", "npwp", "status_kontrak"],
}

NUMERIC_FIELDS = {
    "tenders": ["nilai_pagu", "nilai_hps"],
    "pemenang": ["harga_penawaran", "harga_terkoreksi", "harga_negosiasi"],
    "sppj_kontrak": ["nilai_kontrak", "nilai_pdn", "nilai_umk"],
}

DATE_FIELDS = {
    "tenders": [
        "tgl_pembuatan",
        "tgl_mulai_pengumuman",
        "tgl_selesai_pengumuman",
        "tgl_mulai_sanggah",
        "tgl_selesai_sanggah",
        "created_at",
        "updated_at",
    ],
}


def main() -> int:
    db = SessionLocal()
    ditemukan = 0
    try:
        total = db.execute(text("SELECT COUNT(*) FROM tenders")).scalar() or 0
        print(f"Database : {db.bind.url}")
        print(f"Paket    : {total}\n")

        for table, fields in TEXT_FIELDS.items():
            for field in fields:
                rows = db.execute(
                    text(
                        f"SELECT typeof({field}), COUNT(*) FROM {table} "
                        f"GROUP BY 1 ORDER BY 1"
                    )
                ).all()
                aneh = [(t, n) for t, n in rows if t not in ("text", "null")]
                if aneh:
                    ditemukan += sum(n for _, n in aneh)
                    print(
                        f"[TEKS] {table}.{field}: tipe tidak sesuai -> "
                        f"{', '.join(f'{t} ({n} baris)' for t, n in aneh)}"
                    )

        for table, fields in NUMERIC_FIELDS.items():
            for field in fields:
                rows = db.execute(
                    text(
                        f"SELECT typeof({field}), COUNT(*) FROM {table} "
                        f"GROUP BY 1 ORDER BY 1"
                    )
                ).all()
                aneh = [(t, n) for t, n in rows if t not in ("integer", "real", "null")]
                if aneh:
                    ditemukan += sum(n for _, n in aneh)
                    print(
                        f"[ANGKA] {table}.{field}: tipe tidak sesuai -> "
                        f"{', '.join(f'{t} ({n} baris)' for t, n in aneh)}"
                    )
                for (value,) in db.execute(
                    text(
                        f"SELECT {field} FROM {table} "
                        f"WHERE {field} IS NOT NULL AND typeof({field}) = 'text' "
                        f"LIMIT 5"
                    )
                ).all():
                    if to_float_or_none(value) is None:
                        print(f"    contoh tidak bisa diurai: {value!r}")
                        break

        for table, fields in DATE_FIELDS.items():
            for field in fields:
                for (row_id, value) in db.execute(
                    text(
                        f"SELECT id, {field} FROM {table} "
                        f"WHERE {field} IS NOT NULL AND {field} != '' LIMIT 50"
                    )
                ).all():
                    if to_datetime_or_none(value) is None:
                        ditemukan += 1
                        print(
                            f"[TANGGAL] {table}.{field} id={row_id}: "
                            f"tidak bisa diurai -> {value!r}"
                        )

        if ditemukan == 0:
            print("Bersih: tidak ditemukan data yang berpotensi menyebabkan 500.")
        else:
            print(
                f"\nSelesai. Ditemukan indikasi data kotor pada {ditemukan} nilai.\n"
                "API sekarang tetap melayani data tersebut (nilai diubah ke NULL/"
                "angka), tetapi sebaiknya data di-scrape ulang agar akurat."
            )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
