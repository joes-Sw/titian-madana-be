"""Filter wilayah bertingkat: Pulau Jawa, provinsi, dan kabupaten/kota."""

from __future__ import annotations

import pytest

from app.scraper.wilayah import (
    PROVINSI_JAWA,
    WILAYAH_JAWA,
    cocok,
    info_lokasi,
    is_jawa,
    kanonik,
    provinsi_lokasi,
)


def test_registry_lengkap_6_provinsi_dan_119_wilayah() -> None:
    assert len(PROVINSI_JAWA) == 6
    assert set(WILAYAH_JAWA) == set(PROVINSI_JAWA)
    jumlah = sum(
        len(daftar["kabupaten"]) + len(daftar["kota"])
        for daftar in WILAYAH_JAWA.values()
    )
    assert jumlah == 119


def test_jumlah_per_provinsi() -> None:
    harapan = {
        "DKI Jakarta": 6,
        "Jawa Barat": 27,
        "Jawa Tengah": 35,
        "DI Yogyakarta": 5,
        "Jawa Timur": 38,
        "Banten": 8,
    }
    for provinsi, total in harapan.items():
        daftar = WILAYAH_JAWA[provinsi]
        assert len(daftar["kabupaten"]) + len(daftar["kota"]) == total


def test_info_lokasi_membaca_nama_jenis_dan_provinsi() -> None:
    info = info_lokasi(
        "Jl. Taman Suropati No.2, Jakarta Pusat - Jakarta Pusat (Kota)"
    )
    assert info.nama == "jakarta pusat"
    assert info.jenis == "kota"
    assert info.provinsi == "DKI Jakarta"

    info = info_lokasi("Tenggarong - Kutai Kartanegara (Kab.)")
    assert info.nama == "kutai kartanegara"
    assert info.jenis == "kabupaten"
    assert info.provinsi is None


@pytest.mark.parametrize(
    ("lokasi", "provinsi"),
    [
        ("Jl. Asia Afrika - Bandung (Kota)", "Jawa Barat"),
        ("Jl. Raya - Bandung (Kab.)", "Jawa Barat"),
        ("Jl. Pemuda - Semarang (Kota)", "Jawa Tengah"),
        ("Jl. Malioboro - Yogyakarta (Kota)", "DI Yogyakarta"),
        ("Jl. Kaliurang - Sleman (Kab.)", "DI Yogyakarta"),
        ("Jl. Tunjungan - Surabaya (Kota)", "Jawa Timur"),
        ("Jl. Ahmad Yani - Tangerang Selatan (Kota)", "Banten"),
        ("Kepulauan Seribu (Kab.)", "DKI Jakarta"),
        ("Jakarta Selatan", "DKI Jakarta"),
        ("Bandung", "Jawa Barat"),
    ],
)
def test_is_jawa_true(lokasi: str, provinsi: str) -> None:
    assert is_jawa(lokasi)
    assert provinsi_lokasi(lokasi) == provinsi


@pytest.mark.parametrize(
    "lokasi",
    [
        None,
        "",
        "Tenggarong - Kutai Kartanegara (Kab.)",
        "Jl. Gatot Subroto - Medan (Kota)",
        "Jl. Gajah Mada - Buleleng (Kab.)",
        "Martapura - Banjar (Kab.)",  # Kabupaten Banjar = Kalimantan Selatan
    ],
)
def test_is_jawa_false(lokasi: str | None) -> None:
    assert not is_jawa(lokasi)


def test_banjar_kota_java_tetapi_kabupaten_bukan() -> None:
    assert is_jawa("Jl. Raya - Banjar (Kota)")
    assert not is_jawa("Martapura - Banjar (Kab.)")


@pytest.mark.parametrize(
    ("nilai", "harapan"),
    [
        ("", ""),
        (None, ""),
        ("jawa", "jawa"),
        ("Pulau Jawa", "jawa"),
        ("Jabar", "jawa barat"),
        ("JAWA BARAT", "jawa barat"),
        ("jateng", "jawa tengah"),
        ("Jatim", "jawa timur"),
        ("DKI", "dki jakarta"),
        ("jakarta", "dki jakarta"),
        ("DIY", "di yogyakarta"),
        ("jogja", "di yogyakarta"),
        ("bandung", "bandung"),
        ("Kota Bandung", "kota bandung"),
        ("Kab. Bandung", "kabupaten bandung"),
        ("kota yogyakarta", "kota yogyakarta"),
        ("solo", "surakarta"),
        ("tangsel", "tangerang selatan"),
        ("kabupaten administrasi kepulauan seribu", "kabupaten kepulauan seribu"),
    ],
)
def test_kanonik(nilai: str | None, harapan: str) -> None:
    assert kanonik(nilai) == harapan


@pytest.mark.parametrize(
    "nilai",
    [
        "kalimantan",
        "kabupaten banjar",
        "kota kutai kartanegara",
        "bukan wilayah",
    ],
)
def test_kanonik_menolak_di_luar_jawa_atau_tidak_valid(nilai: str) -> None:
    with pytest.raises(ValueError):
        kanonik(nilai)


def test_cocok_tingkat_provinsi_dan_kabupaten_kota() -> None:
    bandung_kota = "Jl. Asia Afrika - Bandung (Kota)"
    bandung_kab = "Jl. Raya - Bandung (Kab.)"
    surabaya = "Jl. Tunjungan - Surabaya (Kota)"
    sleman = "Jl. Kaliurang - Sleman (Kab.)"

    assert cocok(bandung_kota, "jawa")
    assert cocok(bandung_kota, "jawa barat")
    assert cocok(bandung_kota, "jabar")
    assert not cocok(bandung_kota, "jawa timur")
    assert not cocok(bandung_kota, "jatim")

    assert cocok(bandung_kota, "bandung")
    assert cocok(bandung_kota, "kota bandung")
    assert not cocok(bandung_kota, "kabupaten bandung")
    assert cocok(bandung_kab, "kabupaten bandung")
    assert not cocok(bandung_kab, "kota bandung")

    assert cocok(surabaya, "jawa timur")
    assert cocok(surabaya, "surabaya")
    assert not cocok(surabaya, "jawa barat")

    # "yogyakarta" = provinsi DIY; "kota yogyakarta" = hanya Kota Yogyakarta.
    assert cocok(sleman, "yogyakarta")
    assert cocok(sleman, "diy")
    assert not cocok(sleman, "kota yogyakarta")


def test_cocok_menolak_lokasi_di_luar_jawa() -> None:
    medan = "Jl. Gatot Subroto - Medan (Kota)"
    assert not cocok(medan, "jawa")
    assert not cocok(medan, "jawa barat")

    banjar_kab = "Martapura - Banjar (Kab.)"
    assert not cocok(banjar_kab, "jawa")
    assert not cocok(banjar_kab, "banjar")


def test_cocok_tanpa_filter_selalu_true() -> None:
    assert cocok(None, "")
    assert cocok("lokasi apa saja", None)


def test_cocok_nilai_filter_tidak_dikenal_melempar_error() -> None:
    with pytest.raises(ValueError):
        cocok("Jl. Asia Afrika - Bandung (Kota)", "kalimantan")
    with pytest.raises(ValueError):
        cocok(None, "kalimantan")
