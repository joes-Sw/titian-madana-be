"""Tes penerapan hasil jadwal ke kolom tanggal (backfill)."""

from __future__ import annotations

from datetime import datetime

from app.models import Tender
from scripts.backfill_jadwal import ada_tanggal_kosong, terapkan_tanggal

FLAT = {
    "tgl_mulai_pengumuman": datetime(2026, 5, 2, 18, 0),
    "tgl_selesai_pengumuman": datetime(2026, 5, 3, 11, 59),
    "tgl_mulai_sanggah": datetime(2026, 5, 3, 15, 0),
    "tgl_selesai_sanggah": datetime(2026, 5, 3, 23, 59),
}


def test_ada_tanggal_kosong() -> None:
    assert ada_tanggal_kosong(Tender(id="1"))
    assert not ada_tanggal_kosong(Tender(id="1", **FLAT))


def test_terapkan_tanggal_mengisi_kolom_kosong() -> None:
    tender = Tender(id="1")

    diisi = terapkan_tanggal(tender, FLAT)

    assert diisi == [
        "tgl_mulai_pengumuman",
        "tgl_selesai_pengumuman",
        "tgl_mulai_sanggah",
        "tgl_selesai_sanggah",
    ]
    assert tender.tgl_mulai_pengumuman == datetime(2026, 5, 2, 18, 0)
    assert tender.tgl_selesai_sanggah == datetime(2026, 5, 3, 23, 59)


def test_terapkan_tanggal_tidak_menimpa_tanpa_flag() -> None:
    lama = datetime(2025, 1, 1, 8, 0)
    tender = Tender(
        id="1",
        tgl_mulai_pengumuman=lama,
        tgl_selesai_pengumuman=lama,
        tgl_mulai_sanggah=lama,
        tgl_selesai_sanggah=lama,
    )

    assert terapkan_tanggal(tender, FLAT) == []
    assert tender.tgl_mulai_pengumuman == lama


def test_terapkan_tanggal_menimpa_dengan_flag() -> None:
    lama = datetime(2025, 1, 1, 8, 0)
    tender = Tender(
        id="1",
        tgl_mulai_pengumuman=lama,
        tgl_selesai_pengumuman=lama,
        tgl_mulai_sanggah=lama,
        tgl_selesai_sanggah=lama,
    )

    diisi = terapkan_tanggal(tender, FLAT, timpa=True)

    assert len(diisi) == 4
    assert tender.tgl_mulai_pengumuman == datetime(2026, 5, 2, 18, 0)


def test_terapkan_tanggal_mengabaikan_nilai_none() -> None:
    tender = Tender(id="1")
    flat = {**FLAT, "tgl_mulai_sanggah": None, "tgl_selesai_sanggah": None}

    diisi = terapkan_tanggal(tender, flat)

    assert "tgl_mulai_sanggah" not in diisi
    assert tender.tgl_mulai_sanggah is None
