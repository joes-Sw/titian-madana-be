"""Regresi untuk error 500 ``database is locked`` pada endpoint baca.

Sebelum perbaikan, ``GET /api/tenders`` bisa gagal 500 ketika proses scraping
menulis ke SQLite, karena SQLite memakai journal mode ``delete`` dan transaksi
tulis ditahan selama request HTTP ke SPSE.
"""

from __future__ import annotations

import asyncio
import sqlite3
import time

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import build_engine
from app.main import handle_database_busy
from app.models import Tender
from app.scraper.service import ScraperService


@pytest.fixture()
def file_engine(tmp_path):
    """Engine SQLite berbasis file (bukan in-memory) agar kunci nyata teruji."""
    engine = build_engine(f"sqlite:///{tmp_path / 'uji.db'}")
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def session_factory(file_engine):
    return sessionmaker(
        bind=file_engine, autoflush=False, autocommit=False, future=True
    )


def test_engine_sqlite_memakai_wal(file_engine):
    with file_engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar() >= 5000


def test_baca_tetap_berjalan_saat_ada_transaksi_tulis(
    file_engine, session_factory
):
    """Pembaca tidak boleh terblokir oleh penulis (perilaku WAL)."""
    with session_factory() as db:
        db.add(Tender(id="T1", judul="Awal", jenis_paket="tender"))
        db.commit()

    raw = sqlite3.connect(
        str(file_engine.url.database), isolation_level=None, timeout=0.1
    )
    try:
        raw.execute("BEGIN IMMEDIATE")
        raw.execute("UPDATE tenders SET judul = 'sedang ditulis' WHERE id = 'T1'")

        started = time.monotonic()
        with session_factory() as db:
            judul = db.scalar(select(Tender.judul).where(Tender.id == "T1"))
        elapsed = time.monotonic() - started
    finally:
        raw.execute("ROLLBACK")
        raw.close()

    assert judul == "Awal"  # pembaca melihat data yang sudah committed
    assert elapsed < 2, "pembacaan tidak boleh menunggu kunci tulis"


class _FakeClient:
    """Client palsu: tidak ada HTTP sungguhan, hanya mencatat urutan panggilan."""

    def __init__(self, events: list[tuple[str, str]]) -> None:
        self.events = events

    def html(self, path: str, referer: str) -> str:
        self.events.append(("http", path))
        return ""


def test_scraper_menyelesaikan_http_sebelum_menulis_db(session_factory, file_engine):
    """Transaksi tulis tidak boleh ditahan selama request HTTP ke SPSE."""
    events: list[tuple[str, str]] = []

    def _record(_conn, _cursor, statement, _params, _context, _many) -> None:
        head = statement.lstrip().split(None, 1)[0].upper()
        if head in {"INSERT", "UPDATE", "DELETE"}:
            events.append(("sql", statement))

    listener = event.listen(file_engine, "before_cursor_execute", _record)
    try:
        with session_factory() as db:
            db.add(Tender(id="T2", judul="Awal", jenis_paket="tender"))
            db.commit()
            tender = db.get(Tender, "T2")
            events.clear()

            service = ScraperService(db, client=_FakeClient(events))
            service._enrich(tender, "tender")
            db.commit()
    finally:
        event.remove(file_engine, "before_cursor_execute", _record)

    kinds = [kind for kind, _ in events]
    assert "http" in kinds, "seharusnya ada panggilan HTTP"
    assert "sql" in kinds, "seharusnya ada penulisan ke DB"

    last_http = max(i for i, kind in enumerate(kinds) if kind == "http")
    first_sql = kinds.index("sql")
    assert first_sql > last_http, (
        "semua HTTP harus selesai sebelum penulisan DB dimulai; "
        f"urutan tercatat: {kinds}"
    )


def _operational_error(message: str) -> OperationalError:
    return OperationalError(
        "SELECT 1", {}, sqlite3.OperationalError(message)
    )


def test_handler_mengubah_database_locked_menjadi_503():
    response = asyncio.run(
        handle_database_busy(None, _operational_error("database is locked"))
    )
    assert response.status_code == 503
    assert "sibuk" in response.body.decode()


def test_handler_tidak_menelan_error_database_lain():
    with pytest.raises(OperationalError):
        asyncio.run(
            handle_database_busy(None, _operational_error("no such table: tenders"))
        )
