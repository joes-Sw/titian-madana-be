"""Utilitas rentang tanggal inklusif untuk scraping paket SPSE.

Filter tanggal dipakai untuk membatasi paket yang disimpan, mis. hanya paket
dengan tanggal pengumuman 10 November 2026 sampai 25 Desember 2026.
"""

from __future__ import annotations

from datetime import date, datetime

NilaiTanggal = str | date | datetime | None


def ke_tanggal(nilai: NilaiTanggal) -> date | None:
    """Ubah nilai tanggal (string ISO/``date``/``datetime``) menjadi ``date``.

    ``None`` dan string kosong menghasilkan ``None``. String harus berformat
    ``YYYY-MM-DD``.
    """
    if nilai is None:
        return None
    if isinstance(nilai, datetime):
        return nilai.date()
    if isinstance(nilai, date):
        return nilai
    if isinstance(nilai, str):
        teks = nilai.strip()
        if not teks:
            return None
        try:
            return date.fromisoformat(teks)
        except ValueError as exc:
            raise ValueError(
                f"tanggal tidak valid: {nilai!r} (gunakan format YYYY-MM-DD)"
            ) from exc
    raise ValueError(f"nilai tanggal tidak dikenal: {nilai!r}")


def validasi_rentang(
    tanggal_awal: NilaiTanggal,
    tanggal_akhir: NilaiTanggal,
) -> tuple[date | None, date | None]:
    """Validasi rentang dan kembalikan bentuk ``date``.

    ``None`` berarti tanpa batas. Melempar ``ValueError`` bila tanggal akhir
    lebih awal daripada tanggal awal.
    """
    awal = ke_tanggal(tanggal_awal)
    akhir = ke_tanggal(tanggal_akhir)
    if awal is not None and akhir is not None and akhir < awal:
        raise ValueError(
            f"tanggal akhir ({akhir}) tidak boleh lebih awal "
            f"dari tanggal awal ({awal})"
        )
    return awal, akhir


def dalam_rentang(
    nilai: NilaiTanggal,
    tanggal_awal: date | None,
    tanggal_akhir: date | None,
) -> bool:
    """True bila ``nilai`` berada di dalam rentang inklusif.

    Bila rentang kosong (keduanya ``None``), semua nilai lolos. Tanggal yang
    tidak tersedia atau tidak bisa dibaca dianggap di luar rentang.
    """
    if tanggal_awal is None and tanggal_akhir is None:
        return True

    try:
        tanggal = ke_tanggal(nilai)
    except ValueError:
        return False
    if tanggal is None:
        return False

    if tanggal_awal is not None and tanggal < tanggal_awal:
        return False
    if tanggal_akhir is not None and tanggal > tanggal_akhir:
        return False
    return True
