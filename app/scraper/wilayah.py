"""Filter wilayah bertingkat untuk hasil scraping SPSE.

Lokasi pekerjaan di SPSE berbentuk seperti::

    "Jl. Taman Suropati No.2, Jakarta Pusat - Jakarta Pusat (Kota)"
    "Tenggarong - Kutai Kartanegara (Kab.)"
    "Jl. Asia Afrika - Bandung (Kota)"

Bagian setelah tanda "-" terakhir adalah nama kota/kabupaten, diikuti penanda
``(Kota)`` atau ``(Kab.)``. Modul ini memetakan nama tersebut ke provinsi di
Pulau Jawa, sehingga filter dapat dipilih pada tiga tingkat:

- ``jawa`` / ``pulau jawa`` : seluruh Pulau Jawa
- ``jawa barat``, ``jawa tengah``, ``jawa timur``, ``banten``,
  ``dki jakarta``, ``di yogyakarta`` (beserta alias seperti ``jabar``,
  ``jateng``, ``jatim``, ``diy``, ``jogja``) : satu provinsi
- nama kabupaten/kota, mis. ``bandung``, ``kota bandung``,
  ``kabupaten bandung``, ``surabaya`` : satu wilayah

Filter tetap **hanya** menerima wilayah di 6 provinsi Pulau Jawa; nilai lain
(mis. ``kalimantan``) ditolak dengan ``ValueError``.
"""

from __future__ import annotations

import re
from typing import NamedTuple

# Enam provinsi di Pulau Jawa.
PROVINSI_JAWA: tuple[str, ...] = (
    "DKI Jakarta",
    "Jawa Barat",
    "Jawa Tengah",
    "DI Yogyakarta",
    "Jawa Timur",
    "Banten",
)

# Daftar lengkap 119 kabupaten/kota di Pulau Jawa (data resmi 2026).
# Nama yang sama dapat muncul sebagai kabupaten dan kota (mis. Bandung).
WILAYAH_JAWA: dict[str, dict[str, tuple[str, ...]]] = {
    "DKI Jakarta": {
        "kabupaten": ("Kepulauan Seribu",),
        "kota": (
            "Jakarta Pusat",
            "Jakarta Selatan",
            "Jakarta Barat",
            "Jakarta Timur",
            "Jakarta Utara",
        ),
    },
    "Jawa Barat": {
        "kabupaten": (
            "Bandung",
            "Bandung Barat",
            "Bekasi",
            "Bogor",
            "Ciamis",
            "Cianjur",
            "Cirebon",
            "Garut",
            "Indramayu",
            "Karawang",
            "Kuningan",
            "Majalengka",
            "Pangandaran",
            "Purwakarta",
            "Subang",
            "Sukabumi",
            "Sumedang",
            "Tasikmalaya",
        ),
        "kota": (
            "Bandung",
            "Bekasi",
            "Bogor",
            "Cimahi",
            "Depok",
            "Sukabumi",
            "Tasikmalaya",
            "Banjar",
            "Cirebon",
        ),
    },
    "Jawa Tengah": {
        "kabupaten": (
            "Banjarnegara",
            "Banyumas",
            "Batang",
            "Blora",
            "Boyolali",
            "Brebes",
            "Cilacap",
            "Demak",
            "Grobogan",
            "Jepara",
            "Karanganyar",
            "Kebumen",
            "Kendal",
            "Klaten",
            "Kudus",
            "Magelang",
            "Pati",
            "Pekalongan",
            "Pemalang",
            "Purbalingga",
            "Purworejo",
            "Rembang",
            "Semarang",
            "Sragen",
            "Sukoharjo",
            "Tegal",
            "Temanggung",
            "Wonogiri",
            "Wonosobo",
        ),
        "kota": (
            "Magelang",
            "Pekalongan",
            "Salatiga",
            "Semarang",
            "Surakarta",
            "Tegal",
        ),
    },
    "DI Yogyakarta": {
        "kabupaten": ("Kulon Progo", "Bantul", "Gunungkidul", "Sleman"),
        "kota": ("Yogyakarta",),
    },
    "Jawa Timur": {
        "kabupaten": (
            "Bangkalan",
            "Banyuwangi",
            "Blitar",
            "Bojonegoro",
            "Bondowoso",
            "Gresik",
            "Jember",
            "Jombang",
            "Kediri",
            "Lamongan",
            "Lumajang",
            "Madiun",
            "Magetan",
            "Malang",
            "Mojokerto",
            "Nganjuk",
            "Ngawi",
            "Pacitan",
            "Pamekasan",
            "Pasuruan",
            "Ponorogo",
            "Probolinggo",
            "Sampang",
            "Sidoarjo",
            "Situbondo",
            "Sumenep",
            "Trenggalek",
            "Tuban",
            "Tulungagung",
        ),
        "kota": (
            "Batu",
            "Blitar",
            "Kediri",
            "Madiun",
            "Malang",
            "Mojokerto",
            "Pasuruan",
            "Probolinggo",
            "Surabaya",
        ),
    },
    "Banten": {
        "kabupaten": ("Lebak", "Pandeglang", "Serang", "Tangerang"),
        "kota": ("Cilegon", "Serang", "Tangerang", "Tangerang Selatan"),
    },
}

# Alias provinsi yang sering dipakai di UI/CLI.
_PROVINSI_ALIASES: dict[str, str] = {
    "dki jakarta": "DKI Jakarta",
    "dki": "DKI Jakarta",
    "jakarta": "DKI Jakarta",
    "jakarta raya": "DKI Jakarta",
    "jawa barat": "Jawa Barat",
    "jabar": "Jawa Barat",
    "jawa tengah": "Jawa Tengah",
    "jateng": "Jawa Tengah",
    "di yogyakarta": "DI Yogyakarta",
    "diy": "DI Yogyakarta",
    "yogyakarta": "DI Yogyakarta",
    "jogja": "DI Yogyakarta",
    "jogjakarta": "DI Yogyakarta",
    "jawa timur": "Jawa Timur",
    "jatim": "Jawa Timur",
    "banten": "Banten",
}

# Alias nama kabupaten/kota (termasuk singkatan yang umum).
_REGION_ALIASES: dict[str, str] = {
    "solo": "surakarta",
    "jogja": "yogyakarta",
    "jogjakarta": "yogyakarta",
    "jaksel": "jakarta selatan",
    "jakpus": "jakarta pusat",
    "jakbar": "jakarta barat",
    "jaktim": "jakarta timur",
    "jakut": "jakarta utara",
    "kep seribu": "kepulauan seribu",
    "kulonprogo": "kulon progo",
    "gunung kidul": "gunungkidul",
    "tangsel": "tangerang selatan",
}

# Sufiks "(Kota)" / "(Kab.)" pada akhir string lokasi.
_LOKASI_RE = re.compile(
    r"(?:^|-\s*)(?P<nama>[^-()]+?)\s*"
    r"\(\s*(?P<jenis>kota|kabupaten|kab)\.?\s*\)\s*$",
    re.IGNORECASE,
)

# Awalan jenis wilayah yang perlu dibuang sebelum mencocokkan nama.
_PREFIX_RE = re.compile(
    r"^(?:kabupaten|kab|kota|administrasi)\b\s*", re.IGNORECASE
)

# Awalan jenis pada nilai filter, mis. "kota bandung" / "kab. bandung".
_FILTER_JENIS_RE = re.compile(
    r"^(kota|kabupaten|kab)\s+(.+)$", re.IGNORECASE
)


class LokasiInfo(NamedTuple):
    """Hasil pembacaan string lokasi SPSE."""

    nama: str | None
    jenis: str | None
    provinsi: str | None


def _rapikan(teks: object) -> str:
    """Huruf kecil, tanda baca menjadi spasi, spasi dirapikan."""
    return re.sub(
        r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(teks).lower())
    ).strip()


def _rapikan_lokasi(teks: object) -> str:
    """Normalisasi ringan: pertahankan ``-`` dan ``()`` untuk parsing lokasi."""
    return re.sub(r"\s+", " ", str(teks).lower()).strip()


def _kunci(nama: object) -> str:
    """Normalisasi nama wilayah agar toleran penulisan dan singkatan."""
    teks = _rapikan(nama)
    while True:
        baru = _PREFIX_RE.sub("", teks).strip()
        if baru == teks:
            break
        teks = baru
    return _REGION_ALIASES.get(teks, teks)


def _build_index() -> tuple[
    dict[tuple[str, str], str], dict[str, set[str]], dict[str, set[str]]
]:
    """Bangun indeks (nama, jenis) -> provinsi beserta varian jenisnya."""
    per_key: dict[tuple[str, str], str] = {}
    jenis: dict[str, set[str]] = {}
    provinsi: dict[str, set[str]] = {}
    for nama_provinsi, daftar in WILAYAH_JAWA.items():
        for nama_jenis in ("kabupaten", "kota"):
            for nama_wilayah in daftar[nama_jenis]:
                kunci = _kunci(nama_wilayah)
                per_key[(kunci, nama_jenis)] = nama_provinsi
                jenis.setdefault(kunci, set()).add(nama_jenis)
                provinsi.setdefault(kunci, set()).add(nama_provinsi)
    return per_key, jenis, provinsi


_REGION_PROVINSI, _REGION_JENIS, _REGION_PROVINSI_NAMES = _build_index()


def _parse_filter(wilayah: str) -> tuple[str | None, str]:
    """Pisahkan jenis (kota/kabupaten) dan nama pada nilai filter."""
    teks = _rapikan(wilayah)
    match = _FILTER_JENIS_RE.match(teks)
    if match:
        jenis = (
            "kota" if match.group(1).lower() == "kota" else "kabupaten"
        )
        nama = _kunci(match.group(2))
    else:
        jenis = None
        nama = _kunci(teks)
    return jenis, nama


def kanonik(wilayah: str | None) -> str:
    """Validasi nilai filter dan kembalikan bentuk bakunya.

    Nilai kosong/``None`` berarti tanpa filter. Melempar ``ValueError`` bila
    nilai bukan ``jawa``, bukan provinsi di Jawa, dan bukan kabupaten/kota di
    Jawa.
    """
    if wilayah is None or not str(wilayah).strip():
        return ""

    jenis, nama = _parse_filter(str(wilayah))

    if nama in ("jawa", "pulau jawa"):
        return "jawa"

    # Nama provinsi (mis. "jabar", "jogja") diprioritaskan saat tanpa jenis.
    if jenis is None and nama in _PROVINSI_ALIASES:
        return _PROVINSI_ALIASES[nama].lower()

    if nama in _REGION_JENIS:
        if jenis is not None and jenis not in _REGION_JENIS[nama]:
            raise ValueError(
                f"wilayah tidak ada di Pulau Jawa: {wilayah!r} "
                f"({jenis} {nama} tidak terdaftar)"
            )
        return f"{jenis} {nama}" if jenis else nama

    if nama in _PROVINSI_ALIASES:
        raise ValueError(
            f"jenis wilayah tidak valid untuk {wilayah!r}: "
            f"{_PROVINSI_ALIASES[nama]} adalah provinsi"
        )

    raise ValueError(
        f"filter wilayah tidak dikenal: {wilayah!r} "
        "(gunakan 'jawa', nama provinsi di Jawa, atau nama kabupaten/kota "
        "di Jawa)"
    )


def _provinsi_dari_teks(teks: str) -> str | None:
    """Tebak provinsi dari teks lokasi yang tidak memiliki sufiks (Kota/Kab.)."""
    kunci = _kunci(teks)
    if not kunci:
        return None

    # Lokasi hanya berisi nama kabupaten/kota, mis. "Bandung".
    if kunci in _REGION_JENIS:
        kandidat = _REGION_PROVINSI_NAMES.get(kunci, set())
        if len(kandidat) == 1:
            return next(iter(kandidat))

    # Nama provinsi yang tertulis langsung di string lokasi.
    for alias in sorted(_PROVINSI_ALIASES, key=len, reverse=True):
        pola = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
        if re.search(pola, kunci):
            return _PROVINSI_ALIASES[alias]
    return None


def info_lokasi(lokasi: str | None) -> LokasiInfo:
    """Baca string lokasi SPSE menjadi (nama, jenis, provinsi)."""
    if not lokasi:
        return LokasiInfo(None, None, None)

    teks = _rapikan_lokasi(lokasi)
    match = _LOKASI_RE.search(teks)
    if match:
        nama = _kunci(match.group("nama"))
        jenis_raw = match.group("jenis").lower()
        jenis = "kabupaten" if jenis_raw.startswith("kab") else "kota"
        provinsi = _REGION_PROVINSI.get((nama, jenis))
        if provinsi is None and nama in _PROVINSI_ALIASES:
            provinsi = _PROVINSI_ALIASES[nama]
        return LokasiInfo(nama, jenis, provinsi)

    # Tanpa sufiks: hanya andalkan nama provinsi/kabupaten-kota yang tertulis.
    return LokasiInfo(None, None, _provinsi_dari_teks(teks))


def locality(lokasi: str | None) -> str | None:
    """Ambil nama kota/kabupaten dari string lokasi SPSE."""
    return info_lokasi(lokasi).nama


def provinsi_lokasi(lokasi: str | None) -> str | None:
    """Nama provinsi lokasi, atau ``None`` bila di luar Pulau Jawa."""
    return info_lokasi(lokasi).provinsi


def is_jawa(lokasi: str | None) -> bool:
    """True bila lokasi berada di salah satu dari 6 provinsi Pulau Jawa."""
    return provinsi_lokasi(lokasi) is not None


def cocok(lokasi: str | None, wilayah: str | None) -> bool:
    """Cek apakah lokasi cocok dengan filter wilayah.

    ``wilayah`` kosong/``None`` berarti tanpa filter (semua lolos). Nilai
    filter divalidasi lebih dulu, sehingga nilai di luar Jawa selalu ditolak.
    """
    kunci = kanonik(wilayah)
    if not kunci:
        return True

    info = info_lokasi(lokasi)

    if kunci == "jawa":
        return info.provinsi is not None

    jenis_filter, nama_filter = _parse_filter(kunci)
    if jenis_filter is None and nama_filter in _PROVINSI_ALIASES:
        return info.provinsi == _PROVINSI_ALIASES[nama_filter]

    # Filter kabupaten/kota.
    if info.nama is None:
        if not lokasi or _kunci(lokasi) != nama_filter:
            return False
    elif info.nama != nama_filter:
        return False

    if (
        jenis_filter is not None
        and info.jenis is not None
        and info.jenis != jenis_filter
    ):
        return False

    return info.provinsi is not None
