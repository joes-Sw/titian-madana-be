"""Lengkapi tanggal pengumuman/sanggah dari halaman jadwal SPSE.

Dipakai untuk data lama yang tanggalnya masih kosong, misalnya paket
nontender hasil scrape sebelum pemetaan tahap nontender ditambahkan.

Pemetaan tanggal:

- tender  : tahap bernama "Pengumuman..." dan "Masa Sanggah";
- nontender: "Upload Dokumen Penawaran" -> pengumuman,
  "Klarifikasi Teknis dan Negosiasi" -> sanggah (lihat
  ``app.scraper.parser.flat_from_tahapan``).

Contoh pemakaian::

    # lengkapi semua nontender yang tanggalnya belum lengkap
    python -m scripts.backfill_jadwal --jenis nontender

    # proses semua paket, termasuk yang sudah punya tanggal
    python -m scripts.backfill_jadwal --jenis semua --semua

    # timpa tanggal lama (mis. jadwal berubah)
    python -m scripts.backfill_jadwal --jenis nontender --timpa

    # hanya paket tertentu
    python -m scripts.backfill_jadwal --id 10851292000 --id 10744498000
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loguru import logger  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.logging import setup_logging  # noqa: E402
from app.db.session import SessionLocal, init_db  # noqa: E402
from app.models import Tender  # noqa: E402
from app.scraper import endpoints as ep  # noqa: E402
from app.scraper import parser  # noqa: E402
from app.scraper.client import SpseClient  # noqa: E402

KOLOM_TANGGAL = (
    "tgl_mulai_pengumuman",
    "tgl_selesai_pengumuman",
    "tgl_mulai_sanggah",
    "tgl_selesai_sanggah",
)

CONFIG = {
    "tender": (ep.jadwal_tender, ep.LELANG_LIST),
    "nontender": (ep.jadwal_nontender, ep.NONTENDER_LIST),
}


def ada_tanggal_kosong(tender: Tender) -> bool:
    return any(getattr(tender, kolom) is None for kolom in KOLOM_TANGGAL)


def terapkan_tanggal(
    tender: Tender, flat: dict[str, object], timpa: bool = False
) -> list[str]:
    """Terapkan hasil parse ke objek; kembalikan daftar kolom yang diisi."""
    diisi: list[str] = []
    for kolom in KOLOM_TANGGAL:
        nilai = flat.get(kolom)
        if nilai is None:
            continue
        if not timpa and getattr(tender, kolom) is not None:
            continue
        setattr(tender, kolom, nilai)
        diisi.append(kolom)
    return diisi


def build_parser() -> argparse.ArgumentParser:
    parser_ = argparse.ArgumentParser(
        description=(
            "Isi tanggal pengumuman/sanggah dari halaman jadwal SPSE "
            "untuk data yang sudah tersimpan."
        )
    )
    parser_.add_argument(
        "--jenis",
        choices=("tender", "nontender", "semua"),
        default="nontender",
        help="jenis paket yang diproses (default: nontender)",
    )
    parser_.add_argument(
        "--id",
        action="append",
        dest="ids",
        default=None,
        help="batasi ke ID paket tertentu (boleh diulang)",
    )
    parser_.add_argument(
        "--semua",
        action="store_true",
        help="proses juga paket yang tanggalnya sudah lengkap",
    )
    parser_.add_argument(
        "--timpa",
        action="store_true",
        help="timpa tanggal yang sudah terisi",
    )
    parser_.add_argument(
        "--limit", type=int, default=None, help="batasi jumlah paket"
    )
    parser_.add_argument(
        "--delay",
        type=float,
        default=None,
        help="jeda antar request detik (default dari konfigurasi)",
    )
    return parser_


def main() -> None:
    args = build_parser().parse_args()
    setup_logging()
    init_db()

    db = SessionLocal()
    client = SpseClient(delay=args.delay)
    try:
        stmt = select(Tender).order_by(Tender.id)
        if args.jenis != "semua":
            stmt = stmt.where(Tender.jenis_paket == args.jenis)
        if args.ids:
            stmt = stmt.where(Tender.id.in_(args.ids))

        tenders = list(db.scalars(stmt).all())
        if not args.semua:
            tenders = [t for t in tenders if ada_tanggal_kosong(t)]
        if args.limit is not None:
            tenders = tenders[: args.limit]

        print(f"Paket akan diproses: {len(tenders)}")
        berubah = 0
        gagal = 0

        for nomor, tender in enumerate(tenders, 1):
            jenis = (
                tender.jenis_paket
                if tender.jenis_paket in CONFIG
                else "tender"
            )
            jadwal_fn, referer = CONFIG[jenis]
            try:
                html = client.html(jadwal_fn(tender.id), referer)
                if not html:
                    logger.warning(
                        f"{tender.id}: halaman jadwal tidak ditemukan"
                    )
                    gagal += 1
                    print(f"[{nomor}/{len(tenders)}] {tender.id} | jadwal kosong")
                    continue

                tahapan, flat = parser.parse_jadwal(html, jenis)
                diisi = terapkan_tanggal(tender, flat, args.timpa)
                raw_lama = tender.raw_jadwal
                if tahapan:
                    tender.raw_jadwal = parser.dumps_tahapan(tahapan)

                if diisi or tender.raw_jadwal != raw_lama:
                    db.commit()
                if diisi:
                    berubah += 1

                logger.info(
                    f"{nomor}/{len(tenders)} {tender.id}: "
                    f"{diisi or 'tidak ada tanggal baru'}"
                )
                print(
                    f"[{nomor}/{len(tenders)}] {tender.id} | {jenis} | "
                    f"{', '.join(diisi) or 'tidak ada perubahan'}"
                )
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                gagal += 1
                logger.warning(f"{tender.id}: backfill gagal: {exc}")
                print(f"[{nomor}/{len(tenders)}] {tender.id} | GAGAL: {exc}")

        print("\n===== HASIL BACKFILL =====")
        print(f"diproses : {len(tenders)}")
        print(f"berubah  : {berubah}")
        print(f"gagal    : {gagal}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
