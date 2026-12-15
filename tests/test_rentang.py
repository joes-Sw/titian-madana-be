"""Tes utilitas rentang tanggal scraping."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from app.scraper.rentang import dalam_rentang, ke_tanggal, validasi_rentang


def test_ke_tanggal_dari_berbagai_tipe() -> None:
    assert ke_tanggal(None) is None
    assert ke_tanggal("") is None
    assert ke_tanggal("  ") is None
    assert ke_tanggal("2026-11-10") == date(2026, 11, 10)
    assert ke_tanggal(date(2026, 11, 10)) == date(2026, 11, 10)
    assert ke_tanggal(datetime(2026, 11, 10, 13, 45)) == date(2026, 11, 10)


def test_ke_tanggal_format_salah() -> None:
    with pytest.raises(ValueError):
        ke_tanggal("10 November 2026")
    with pytest.raises(ValueError):
        ke_tanggal(12345)  # type: ignore[arg-type]


def test_validasi_rentang() -> None:
    assert validasi_rentang(None, None) == (None, None)
    assert validasi_rentang("2026-11-10", "2026-12-25") == (
        date(2026, 11, 10),
        date(2026, 12, 25),
    )
    # Satu sisi boleh kosong.
    assert validasi_rentang("2026-11-10", None) == (date(2026, 11, 10), None)
    assert validasi_rentang(None, "2026-12-25") == (None, date(2026, 12, 25))


def test_validasi_rentang_terbalik_ditolak() -> None:
    with pytest.raises(ValueError):
        validasi_rentang("2026-12-25", "2026-11-10")


def test_dalam_rentang_inklusif_dan_batas() -> None:
    awal = date(2026, 11, 10)
    akhir = date(2026, 12, 25)

    assert dalam_rentang(date(2026, 11, 10), awal, akhir)  # batas awal
    assert dalam_rentang(date(2026, 12, 25), awal, akhir)  # batas akhir
    assert dalam_rentang(datetime(2026, 11, 20, 9, 0), awal, akhir)
    assert not dalam_rentang(date(2026, 11, 9), awal, akhir)
    assert not dalam_rentang(date(2026, 12, 26), awal, akhir)
    assert not dalam_rentang(None, awal, akhir)


def test_dalam_rentang_tanpa_batas() -> None:
    assert dalam_rentang(None, None, None)
    assert dalam_rentang("2026-11-10", None, None)
    assert dalam_rentang(None, date(2026, 1, 1), None) is False
