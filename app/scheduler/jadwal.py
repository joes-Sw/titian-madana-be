"""Jadwal scraping yang ramah pengguna <-> ekspresi cron.

User tidak harus menulis cron mentah. Contoh:

- ``frekuensi="jam", setiap=6`` -> ``0 */6 * * *``
- ``frekuensi="harian", jam="01:00"`` -> ``0 1 * * *``
- ``frekuensi="mingguan", hari="senin", jam="09:00"`` -> ``0 9 * * 1``

Ekspresi cron tetap menjadi sumber kebenaran yang disimpan di database.
"""

from __future__ import annotations

import re

NAMA_HARI: dict[int, str] = {
    0: "minggu",
    1: "senin",
    2: "selasa",
    3: "rabu",
    4: "kamis",
    5: "jumat",
    6: "sabtu",
}
KODE_HARI: dict[str, int] = {nama: kode for kode, nama in NAMA_HARI.items()}
KODE_HARI["ahad"] = 0

LABEL_ZONA: dict[str, str] = {
    "Asia/Jakarta": "WIB",
    "Asia/Makassar": "WITA",
    "Asia/Jayapura": "WIT",
    "UTC": "UTC",
}

FREKUENSI_VALID = ("menit", "jam", "harian", "mingguan", "bulanan", "kustom")


def label_zona(timezone: str | None) -> str:
    """Label singkat zona waktu, mis. ``Asia/Jakarta`` -> ``WIB``."""
    if not timezone:
        return "waktu lokal"
    return LABEL_ZONA.get(timezone, timezone)


def _parse_jam(nilai: str | None) -> tuple[int, int]:
    if not nilai:
        raise ValueError("jam wajib diisi dengan format HH:MM, mis. 01:00")
    cocok = re.fullmatch(r"(\d{1,2})[:.](\d{2})", str(nilai).strip())
    if not cocok:
        raise ValueError(
            f"jam tidak valid: {nilai!r} (gunakan format HH:MM, mis. 01:00)"
        )
    jam, menit = (int(bagian) for bagian in cocok.groups())
    if jam > 23 or menit > 59:
        raise ValueError(f"jam tidak valid: {nilai!r} (rentang 00:00-23:59)")
    return jam, menit


def _kode_hari(nilai: str | int) -> int:
    teks = str(nilai).strip().lower()
    if teks in KODE_HARI:
        return KODE_HARI[teks]
    if teks.isdigit() and 0 <= int(teks) <= 6:
        return int(teks)
    raise ValueError(
        f"hari tidak valid: {nilai!r} "
        "(gunakan senin..minggu atau angka 0-6)"
    )


def _parse_hari(nilai: str | int | None) -> str:
    if nilai is None or str(nilai).strip() == "":
        raise ValueError(
            "hari wajib diisi untuk frekuensi mingguan, "
            "mis. 'senin' atau 'senin-jumat'"
        )
    teks = str(nilai).strip().lower()
    if "-" in teks:
        awal, akhir = teks.split("-", 1)
        kode_awal = _kode_hari(awal)
        kode_akhir = _kode_hari(akhir)
        if kode_awal > kode_akhir:
            raise ValueError(
                f"rentang hari tidak valid: {nilai!r} "
                "(urutan hari harus dari awal ke akhir)"
            )
        return f"{kode_awal}-{kode_akhir}"
    return str(_kode_hari(teks))


def bangun_cron(
    *,
    frekuensi: str,
    setiap: int | None = None,
    jam: str | None = None,
    hari: str | int | None = None,
    tanggal: int | None = None,
    cron: str | None = None,
) -> str:
    """Buat ekspresi cron dari pilihan jadwal yang mudah dipahami.

    Melempar ``ValueError`` dengan pesan yang menjelaskan field yang kurang.
    """
    f = str(frekuensi).strip().lower()

    if f == "kustom":
        if not cron or not str(cron).strip():
            raise ValueError("frekuensi 'kustom' membutuhkan ekspresi 'cron'")
        return str(cron).strip()

    if f == "menit":
        if setiap is None:
            raise ValueError(
                "frekuensi 'menit' membutuhkan 'setiap' (1-59), "
                "mis. setiap=30"
            )
        if not 1 <= int(setiap) <= 59:
            raise ValueError("'setiap' untuk frekuensi menit harus 1-59")
        return "* * * * *" if int(setiap) == 1 else f"*/{int(setiap)} * * * *"

    if f == "jam":
        if setiap is None:
            raise ValueError(
                "frekuensi 'jam' membutuhkan 'setiap' (1-23), "
                "mis. setiap=6"
            )
        if not 1 <= int(setiap) <= 23:
            raise ValueError("'setiap' untuk frekuensi jam harus 1-23")
        return "0 * * * *" if int(setiap) == 1 else f"0 */{int(setiap)} * * *"

    if f == "harian":
        jam_, menit_ = _parse_jam(jam)
        return f"{menit_} {jam_} * * *"

    if f == "mingguan":
        jam_, menit_ = _parse_jam(jam)
        kode_hari = _parse_hari(hari)
        return f"{menit_} {jam_} * * {kode_hari}"

    if f == "bulanan":
        jam_, menit_ = _parse_jam(jam)
        if tanggal is None:
            raise ValueError(
                "frekuensi 'bulanan' membutuhkan 'tanggal' (1-31), "
                "mis. tanggal=1"
            )
        if not 1 <= int(tanggal) <= 31:
            raise ValueError("'tanggal' untuk frekuensi bulanan harus 1-31")
        return f"{menit_} {jam_} {int(tanggal)} * *"

    raise ValueError(
        f"frekuensi tidak dikenal: {frekuensi!r} "
        f"(pilih: {', '.join(FREKUENSI_VALID)})"
    )


def _waktu(jam: int, menit: int) -> str:
    return f"{jam:02d}:{menit:02d}"


def _deskripsi_hari(ekspresi: str) -> str | None:
    if re.fullmatch(r"[0-6]", ekspresi):
        return NAMA_HARI[int(ekspresi)].capitalize()
    if re.fullmatch(r"[0-6]-[0-6]", ekspresi):
        awal, akhir = (int(bagian) for bagian in ekspresi.split("-"))
        return (
            f"{NAMA_HARI[awal].capitalize()}–"
            f"{NAMA_HARI[akhir].capitalize()}"
        )
    if re.fullmatch(r"[0-6](,[0-6])+", ekspresi):
        daftar = ekspresi.split(",")
        return ", ".join(NAMA_HARI[int(kode)].capitalize() for kode in daftar)
    return None


def jelaskan_cron(cron: str, timezone: str | None = "Asia/Jakarta") -> str:
    """Ubah ekspresi cron menjadi deskripsi bahasa Indonesia.

    Ekspresi yang tidak dikenali tetap ditampilkan sebagai "Cron kustom".
    """
    zona = label_zona(timezone)
    bagian = str(cron or "").split()
    if len(bagian) != 5:
        return f"Cron kustom: {cron}"

    menit, jam, tanggal, bulan, hari = bagian

    # Setiap menit.
    if menit == "*" and jam == tanggal == bulan == hari == "*":
        return "Setiap menit"

    # Setiap N menit.
    cocok_menit = re.fullmatch(r"\*/(\d+)", menit)
    if cocok_menit and jam == tanggal == bulan == hari == "*":
        jumlah = int(cocok_menit.group(1))
        return f"Setiap {jumlah} menit"

    # Setiap N jam.
    cocok_jam = re.fullmatch(r"\*/(\d+)", jam)
    if menit.isdigit() and cocok_jam and tanggal == bulan == hari == "*":
        jumlah = int(cocok_jam.group(1))
        menit_int = int(menit)
        if jumlah == 1:
            return f"Setiap jam pada menit ke-{menit_int} {zona}"
        daftar_waktu = ", ".join(
            _waktu(h, menit_int) for h in range(0, 24, jumlah)
        )
        return f"Setiap {jumlah} jam ({daftar_waktu} {zona})"

    # Setiap jam.
    if menit.isdigit() and jam == "*" and tanggal == bulan == hari == "*":
        return f"Setiap jam pada menit ke-{int(menit)} {zona}"

    # Jadwal pada jam tertentu.
    if menit.isdigit() and jam.isdigit():
        waktu = _waktu(int(jam), int(menit))

        if tanggal == "*" and bulan == "*" and hari == "*":
            return f"Setiap hari pukul {waktu} {zona}"

        if tanggal == "*" and bulan == "*" and hari not in ("*", "?"):
            nama_hari = _deskripsi_hari(hari)
            if nama_hari is not None:
                return f"Setiap {nama_hari} pukul {waktu} {zona}"

        if tanggal.isdigit() and bulan == "*" and hari == "*":
            return f"Setiap tanggal {int(tanggal)} pukul {waktu} {zona}"

    return f"Cron kustom: {cron} ({zona})"
