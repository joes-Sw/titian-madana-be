"""Filter wilayah (pulau) untuk hasil scraping SPSE.

Lokasi pekerjaan di SPSE berbentuk seperti::

    "Jl. Taman Suropati No.2, Jakarta Pusat - Jakarta Pusat (Kota)"
    "Tenggarong - Kutai Kartanegara (Kab.)"

Bagian setelah tanda "-" terakhir adalah nama kota/kabupaten. Modul ini
memetakan nama tersebut ke provinsi, lalu menentukan apakah lokasinya
berada di Pulau Jawa.
"""

from __future__ import annotations

import re

# Provinsi di Pulau Jawa
PROVINSI_JAWA = {
    "dki jakarta",
    "jakarta",
    "jawa barat",
    "jawa tengah",
    "jawa timur",
    "banten",
    "di yogyakarta",
    "diy",
    "yogyakarta",
}

# Kata kunci provinsi yang biasanya tertulis langsung di string lokasi
_KATA_KUNCI_PROVINSI = (
    "jakarta",
    "dki",
    "jawa barat",
    "jawa tengah",
    "jawa timur",
    "banten",
    "yogyakarta",
    "di yogyakarta",
)

# Nama kota/kabupaten di Pulau Jawa (huruf kecil)
KOTA_KAB_JAWA = {
    # DKI Jakarta
    "jakarta pusat", "jakarta selatan", "jakarta barat", "jakarta timur",
    "jakarta utara", "kepulauan seribu",
    # Jawa Barat
    "bandung", "bandung barat", "bekasi", "bogor", "ciamis", "cianjur",
    "cirebon", "garut", "indramayu", "karawang", "kuningan", "majalengka",
    "pangandaran", "purwakarta", "subang", "sukabumi", "sumedang",
    "tasikmalaya", "cimahi", "depok", "banjar",
    # Jawa Tengah
    "banjarnegara", "banyumas", "batang", "blora", "boyolali", "brebes",
    "cilacap", "demak", "grobogan", "jepara", "karanganyar", "kebumen",
    "kendal", "klaten", "kudus", "magelang", "pati", "pekalongan",
    "pemalang", "purbalingga", "purworejo", "rembang", "semarang", "sragen",
    "sukoharjo", "tegal", "temanggung", "wonogiri", "wonosobo",
    "salatiga", "surakarta", "solo",
    # DI Yogyakarta
    "kulon progo", "kulonprogo", "bantul", "gunungkidul", "gunung kidul",
    "sleman", "yogyakarta",
    # Jawa Timur
    "bangkalan", "banyuwangi", "blitar", "bojonegoro", "bondowoso",
    "gresik", "jember", "jombang", "kediri", "lamongan", "lumajang",
    "madiun", "magetan", "malang", "mojokerto", "nganjuk", "ngawi",
    "pacitan", "pamekasan", "pasuruan", "ponorogo", "probolinggo",
    "sampang", "sidoarjo", "situbondo", "sumenep", "trenggalek", "tuban",
    "tulungagung", "batu", "surabaya",
    # Banten
    "lebak", "pandeglang", "serang", "tangerang", "tangerang selatan",
    "cilegon",
}

_LOCALITY_RE = re.compile(
    r"-\s*([^\-()]+?)\s*\(\s*(?:kota|kab\.?|kabupaten)\s*\)\s*$", re.IGNORECASE
)


def locality(lokasi: str | None) -> str | None:
    """Ambil nama kota/kabupaten dari string lokasi SPSE."""
    if not lokasi:
        return None
    text = re.sub(r"\s+", " ", str(lokasi)).strip()
    match = _LOCALITY_RE.search(text)
    if match:
        return match.group(1).strip().lower()
    return None


def is_jawa(lokasi: str | None) -> bool:
    """True bila lokasi berada di Pulau Jawa."""
    if not lokasi:
        return False
    teks = re.sub(r"\s+", " ", str(lokasi)).lower()

    if any(kata in teks for kata in _KATA_KUNCI_PROVINSI):
        return True

    nama = locality(lokasi)
    return bool(nama and nama in KOTA_KAB_JAWA)


def cocok(lokasi: str | None, wilayah: str | None) -> bool:
    """Cek apakah lokasi cocok dengan filter wilayah.

    ``wilayah`` kosong/None berarti tanpa filter (semua lolos).
    """
    if not wilayah:
        return True
    kunci = wilayah.strip().lower()
    if kunci in ("jawa", "pulau jawa"):
        return is_jawa(lokasi)
    raise ValueError(f"filter wilayah tidak dikenal: {wilayah}")
