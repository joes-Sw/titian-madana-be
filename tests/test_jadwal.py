"""Tes penerjemah jadwal ramah pengguna <-> cron."""

from __future__ import annotations

import pytest

from app.scheduler.jadwal import bangun_cron, jelaskan_cron, label_zona


@pytest.mark.parametrize(
    ("pilihan", "cron"),
    [
        ({"frekuensi": "menit", "setiap": 30}, "*/30 * * * *"),
        ({"frekuensi": "menit", "setiap": 1}, "* * * * *"),
        ({"frekuensi": "jam", "setiap": 6}, "0 */6 * * *"),
        ({"frekuensi": "jam", "setiap": 1}, "0 * * * *"),
        ({"frekuensi": "harian", "jam": "01:00"}, "0 1 * * *"),
        ({"frekuensi": "harian", "jam": "23.45"}, "45 23 * * *"),
        (
            {"frekuensi": "mingguan", "hari": "senin", "jam": "09:00"},
            "0 9 * * 1",
        ),
        (
            {"frekuensi": "mingguan", "hari": "senin-jumat", "jam": "09:30"},
            "30 9 * * 1-5",
        ),
        (
            {"frekuensi": "mingguan", "hari": 0, "jam": "07:15"},
            "15 7 * * 0",
        ),
        (
            {"frekuensi": "bulanan", "tanggal": 1, "jam": "00:00"},
            "0 0 1 * *",
        ),
        (
            {"frekuensi": "kustom", "cron": "0 8 17 * *"},
            "0 8 17 * *",
        ),
    ],
)
def test_bangun_cron(pilihan: dict[str, object], cron: str) -> None:
    assert bangun_cron(**pilihan) == cron  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "pilihan",
    [
        {"frekuensi": "menit"},
        {"frekuensi": "menit", "setiap": 0},
        {"frekuensi": "menit", "setiap": 60},
        {"frekuensi": "jam", "setiap": 24},
        {"frekuensi": "harian"},
        {"frekuensi": "harian", "jam": "24:00"},
        {"frekuensi": "harian", "jam": "pagi"},
        {"frekuensi": "mingguan", "jam": "09:00"},
        {"frekuensi": "mingguan", "hari": "kemarin", "jam": "09:00"},
        {"frekuensi": "mingguan", "hari": "jumat-senin", "jam": "09:00"},
        {"frekuensi": "bulanan", "jam": "09:00"},
        {"frekuensi": "bulanan", "tanggal": 32, "jam": "09:00"},
        {"frekuensi": "kustom"},
        {"frekuensi": "tahunan"},
    ],
)
def test_bangun_cron_menolak_input_tidak_valid(pilihan: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        bangun_cron(**pilihan)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("cron", "teks"),
    [
        ("* * * * *", "Setiap menit"),
        ("*/30 * * * *", "Setiap 30 menit"),
        (
            "0 */6 * * *",
            "Setiap 6 jam (00:00, 06:00, 12:00, 18:00 WIB)",
        ),
        ("0 1 * * *", "Setiap hari pukul 01:00 WIB"),
        ("0 9 * * 1", "Setiap Senin pukul 09:00 WIB"),
        ("30 9 * * 1-5", "Setiap Senin–Jumat pukul 09:30 WIB"),
        ("30 9 * * 1,3,5", "Setiap Senin, Rabu, Jumat pukul 09:30 WIB"),
        ("0 0 1 * *", "Setiap tanggal 1 pukul 00:00 WIB"),
    ],
)
def test_jelaskan_cron(cron: str, teks: str) -> None:
    assert jelaskan_cron(cron) == teks


def test_jelaskan_cron_zona_dan_kustom() -> None:
    assert jelaskan_cron("0 1 * * *", "Asia/Makassar") == (
        "Setiap hari pukul 01:00 WITA"
    )
    assert jelaskan_cron("bukan cron") == "Cron kustom: bukan cron"
    assert jelaskan_cron("0 8 * 6 *") == "Cron kustom: 0 8 * 6 * (WIB)"


def test_label_zona() -> None:
    assert label_zona("Asia/Jakarta") == "WIB"
    assert label_zona("Asia/Jayapura") == "WIT"
    assert label_zona(None) == "waktu lokal"
    assert label_zona("Europe/Paris") == "Europe/Paris"
