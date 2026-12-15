"""Tes filter rentang tanggal pada ``ScraperService`` (tanpa jaringan)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (register models on Base)
from app.db.base import Base
from app.models import Tender
from app.scraper import endpoints as ep
from app.scraper.service import ScraperService

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    future=True,
)
SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, future=True
)


@pytest.fixture()
def db() -> Iterator[Session]:
    Base.metadata.create_all(bind=engine)
    try:
        with SessionLocal() as session:
            yield session
    finally:
        Base.metadata.drop_all(bind=engine)


def _detail_html(
    tgl_pembuatan: str | None = None,
    lokasi: str = "Jakarta Selatan",
) -> str:
    rows = [
        "<tr><th>Nama Tender</th><td>Paket Uji</td></tr>",
        f"<tr><th>Lokasi Pekerjaan</th><td>{lokasi}</td></tr>",
    ]
    if tgl_pembuatan:
        rows.append(
            "<tr><th>Tanggal Pembuatan</th>"
            f"<td>{tgl_pembuatan}</td></tr>"
        )
    return "<html><body><table>" + "".join(rows) + "</table></body></html>"


def _jadwal_html(mulai: str | None) -> str:
    header = (
        "<tr><th>Tahap</th><th>Mulai</th><th>Sampai</th></tr>"
    )
    body = ""
    if mulai is not None:
        body = (
            "<tr><td>1</td><td>Pengumuman Tender</td>"
            f"<td>{mulai}</td><td>{mulai}</td></tr>"
        )
    return (
        "<html><body><table>"
        + header
        + body
        + "</table></body></html>"
    )


def _jadwal_nontender_html() -> str:
    return (
        "<html><body><table>"
        "<tr><th>No</th><th>Tahap</th><th>Mulai</th><th>Sampai</th>"
        "<th>Perubahan</th></tr>"
        "<tr><td>1</td><td>Upload Dokumen Penawaran</td>"
        "<td>2 Mei 2026 18:00</td><td>3 Mei 2026 11:59</td>"
        "<td>Tidak Ada</td></tr>"
        "<tr><td>2</td><td>Pembukaan Dokumen Penawaran</td>"
        "<td>3 Mei 2026 12:00</td><td>3 Mei 2026 12:05</td>"
        "<td>Tidak Ada</td></tr>"
        "<tr><td>3</td><td>Evaluasi Penawaran</td>"
        "<td>3 Mei 2026 12:06</td><td>3 Mei 2026 14:59</td>"
        "<td>Tidak Ada</td></tr>"
        "<tr><td>4</td><td>Klarifikasi Teknis dan Negosiasi</td>"
        "<td>3 Mei 2026 15:00</td><td>3 Mei 2026 23:59</td>"
        "<td>Tidak Ada</td></tr>"
        "<tr><td>5</td><td>Penandatanganan Kontrak</td>"
        "<td>4 Mei 2026 00:00</td><td>11 Mei 2026 23:59</td>"
        "<td>Tidak Ada</td></tr>"
        "</table></body></html>"
    )


def _row(tender_id: str) -> list[object]:
    return [
        tender_id,
        f"Paket {tender_id}",
        "Instansi Uji",
        "Tender Sudah Selesai",
        "",
        "Kualifikasi",
        "Metode",
        "Evaluasi",
        "Barang - TA 2026",
        "5",
        "1000000",
    ]


class FakeClient:
    """Client palsu dengan halaman detail/jadwal yang sudah disiapkan."""

    def __init__(self, pages: dict[str, dict[str, str]]) -> None:
        self.pages = pages
        self.calls: list[str] = []

    def iter_list(
        self, dt_path: str, tahun: int, list_path: str
    ) -> Iterator[list[object]]:
        for tender_id in self.pages:
            yield _row(tender_id)

    def html(self, path: str, referer: str) -> str:
        self.calls.append(path)
        for tender_id, page in self.pages.items():
            if path in (
                ep.pengumumanlelang(tender_id),
                ep.pengumumanpl(tender_id),
            ):
                return page.get("detail", "")
            if path in (
                ep.jadwal_tender(tender_id),
                ep.jadwal_nontender(tender_id),
            ):
                return page.get("jadwal", "")
        # Halaman pemenang/kontrak tidak punya tabel yang dikenal parser.
        return ""


def test_scrape_hanya_menyimpan_paket_dalam_rentang(db: Session) -> None:
    client = FakeClient(
        {
            "DALAM": {"jadwal": _jadwal_html("10 November 2026")},
            "LUAR": {"jadwal": _jadwal_html("9 November 2026")},
            "FALLBACK": {
                "jadwal": _jadwal_html(None),
                "detail": _detail_html("25 Desember 2026"),
            },
            "TANPA_TANGGAL": {
                "jadwal": _jadwal_html(None),
                "detail": _detail_html(None),
            },
        }
    )
    service = ScraperService(
        db,
        client=client,
        tanggal_awal=date(2026, 11, 10),
        tanggal_akhir=date(2026, 12, 25),
    )

    run = service.scrape(
        tahun=2026, tender=True, nontender=False, detail=True
    )

    assert run.status == "success"
    assert run.records_found == 2
    assert set(db.scalars(select(Tender.id)).all()) == {"DALAM", "FALLBACK"}
    assert run.records_new == 2


def test_rentang_satu_sisi_dari_tanggal_awal(db: Session) -> None:
    client = FakeClient(
        {
            "SETELAH": {"jadwal": _jadwal_html("1 Januari 2027")},
            "SEBELUM": {"jadwal": _jadwal_html("1 Januari 2025")},
        }
    )
    service = ScraperService(
        db,
        client=client,
        tanggal_awal=date(2026, 11, 10),
    )

    run = service.scrape(
        tahun=2026, tender=True, nontender=False, detail=True
    )

    assert run.status == "success"
    assert set(db.scalars(select(Tender.id)).all()) == {"SETELAH"}


def test_filter_tanggal_membutuhkan_detail(db: Session) -> None:
    client = FakeClient({"A": {"jadwal": _jadwal_html("10 November 2026")}})
    service = ScraperService(
        db,
        client=client,
        tanggal_awal=date(2026, 11, 10),
    )

    run = service.scrape(
        tahun=2026, tender=True, nontender=False, detail=False
    )

    assert run.status == "failed"
    assert "detail" in (run.error or "")
    assert db.scalars(select(Tender)).all() == []


def test_rentang_terbalik_ditolak_saat_inisialisasi(db: Session) -> None:
    with pytest.raises(ValueError):
        ScraperService(
            db,
            client=FakeClient({}),
            tanggal_awal=date(2026, 12, 25),
            tanggal_akhir=date(2026, 11, 10),
        )


def test_nontender_mengisi_tanggal_dari_jadwal(db: Session) -> None:
    client = FakeClient(
        {
            "NT1": {
                "jadwal": _jadwal_nontender_html(),
                "detail": _detail_html("2 Mei 2026"),
            }
        }
    )
    service = ScraperService(db, client=client)

    run = service.scrape(
        tahun=2026, tender=False, nontender=True, detail=True
    )

    assert run.status == "success"
    tender = db.get(Tender, "NT1")
    assert tender is not None
    assert tender.jenis_paket == "nontender"
    # Pengumuman = Upload Dokumen Penawaran.
    assert tender.tgl_mulai_pengumuman == datetime(2026, 5, 2, 18, 0)
    assert tender.tgl_selesai_pengumuman == datetime(2026, 5, 3, 11, 59)
    # Sanggah = Klarifikasi Teknis dan Negosiasi.
    assert tender.tgl_mulai_sanggah == datetime(2026, 5, 3, 15, 0)
    assert tender.tgl_selesai_sanggah == datetime(2026, 5, 3, 23, 59)
    assert "Klarifikasi Teknis dan Negosiasi" in (tender.raw_jadwal or "")


def test_rentang_tanggal_nontender_memakai_tahap_pertama(db: Session) -> None:
    client = FakeClient(
        {
            "MASUK": {
                "jadwal": _jadwal_nontender_html(),
                "detail": _detail_html("2 Mei 2026"),
            },
            "LUAR": {
                "jadwal": _jadwal_html(None),
                "detail": _detail_html("1 Januari 2025"),
            },
        }
    )
    service = ScraperService(
        db,
        client=client,
        tanggal_awal=date(2026, 5, 2),
        tanggal_akhir=date(2026, 5, 31),
    )

    run = service.scrape(
        tahun=2026, tender=False, nontender=True, detail=True
    )

    assert run.status == "success"
    assert set(db.scalars(select(Tender.id)).all()) == {"MASUK"}
