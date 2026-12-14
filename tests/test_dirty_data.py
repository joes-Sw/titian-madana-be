"""Endpoint tetap melayani database lama yang berisi data "kotor".

Kasus nyata: DB rekan tim diisi lewat import Excel sehingga angka tersimpan
sebagai teks (``"Rp 1.234.567.000"``), tanggal berformat ``"09/09/2026"``, dan
ID/kolom teks berupa angka. Sebelum perbaikan, ``GET /api/tenders`` gagal 500
(``TypeError``/``ResponseValidationError``).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import models  # noqa: F401  (register models on Base)
from app.core.coerce import to_datetime_or_none, to_float_or_none
from app.db.base import Base
from app.db.session import build_engine, get_db
from app.main import app
from app.models import Tender
from app.schemas import PemenangOut, SppjOut, TenderOut


def test_konversi_angka_format_indonesia():
    assert to_float_or_none("Rp 1.234.567.000") == 1_234_567_000.0
    assert to_float_or_none("1.200.000.000,00") == 1_200_000_000.0
    assert to_float_or_none("1.234,56") == 1234.56
    assert to_float_or_none("1.234") == 1234.0
    assert to_float_or_none("1,5") == 1.5
    assert to_float_or_none("1234.56") == 1234.56
    assert to_float_or_none("1,234.56") == 1234.56
    assert to_float_or_none(2500) == 2500.0
    assert to_float_or_none("Belum ada") is None
    assert to_float_or_none("") is None
    assert to_float_or_none(None) is None
    assert to_float_or_none(True) is None


def test_konversi_tanggal_umum():
    assert to_datetime_or_none("2026-09-09T00:00:00") == datetime(2026, 9, 9)
    assert to_datetime_or_none("09/09/2026") == datetime(2026, 9, 9)
    assert to_datetime_or_none("2026-09-09 14:30:00") == datetime(
        2026, 9, 9, 14, 30
    )
    assert to_datetime_or_none("0000-00-00 00:00:00") is None
    assert to_datetime_or_none("bukan tanggal") is None
    assert to_datetime_or_none(None) is None


def test_tenderout_menoleransi_data_ala_excel():
    tender = TenderOut.model_validate(
        {
            "id": 12345,
            "jenis_paket": "nontender",
            "judul": "Paket hasil import",
            "tahun_anggaran": 2026,
            "versi_spse": 5,
            "nilai_pagu": "Rp 1.234.567.000",
            "nilai_hps": "1.200.000.000,00",
            "tgl_pembuatan": "09/09/2026",
            "created_at": "0000-00-00 00:00:00",
            "updated_at": None,
        }
    )
    assert tender.id == "12345"
    assert tender.tahun_anggaran == "2026"
    assert tender.versi_spse == "5"
    assert tender.nilai_pagu == 1_234_567_000.0
    assert tender.nilai_hps == 1_200_000_000.0
    assert tender.tgl_pembuatan == datetime(2026, 9, 9)
    assert tender.created_at is None


def test_pemenang_dan_sppj_menoleransi_nilai_kotor():
    pemenang = PemenangOut.model_validate(
        {
            "id": 1,
            "npwp": 123456789,
            "harga_penawaran": "Rp 1.000.000,00",
            "harga_terkoreksi": "salah",
        }
    )
    assert pemenang.npwp == "123456789"
    assert pemenang.harga_penawaran == 1_000_000.0
    assert pemenang.harga_terkoreksi is None

    sppj = SppjOut.model_validate({"id": 1, "nilai_kontrak": "Rp 2.500.000"})
    assert sppj.nilai_kontrak == 2_500_000.0


@pytest.fixture()
def dirty_db(tmp_path) -> Generator[sessionmaker, None, None]:
    db_path = tmp_path / "kotor.db"
    engine = build_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, future=True)

    # Tulis lewat sqlite3 mentah supaya nilai kotor benar-benar tersimpan.
    raw = sqlite3.connect(str(db_path))
    raw.execute(
        "INSERT INTO tenders "
        "(id, jenis_paket, judul, tahun_anggaran, nilai_pagu, nilai_hps, "
        " versi_spse, tgl_pembuatan, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            12345,
            "nontender",
            "Paket hasil import Excel",
            2026,
            "Rp 1.234.567.000",
            "1.200.000.000,00",
            5,
            "09/09/2026",
            "2026-09-24 12:00:00",
            "2026-09-24 12:00:00",
        ),
    )
    raw.commit()
    raw.close()

    try:
        yield Session
    finally:
        engine.dispose()


def test_orm_tetap_bisa_membaca_kolom_angka_kotor(dirty_db):
    with dirty_db() as db:
        tender = db.scalars(select(Tender)).one()
        assert tender.nilai_pagu == 1_234_567_000.0
        assert tender.nilai_hps == 1_200_000_000.0


def test_endpoint_tenders_tetap_200_untuk_data_kotor(dirty_db):
    def _override_get_db() -> Generator[Session, None, None]:
        db = dirty_db()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/tenders")
        detail_response = client.get("/api/tenders/12345")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == "12345"
    assert item["tahun_anggaran"] == "2026"
    assert item["nilai_pagu"] == 1_234_567_000.0
    assert item["tgl_pembuatan"].startswith("2026-09-09")

    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == "12345"
