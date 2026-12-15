from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ScrapeMode = Literal["manual", "auto"]


class ScrapeSettingOut(BaseModel):
    """Pengaturan scraping saat ini + status jadwal otomatis."""

    model_config = ConfigDict(from_attributes=True)

    mode: ScrapeMode = Field(description="Mode scraping: `manual` atau `auto`.")
    cron: str = Field(
        description="Ekspresi cron 5-field untuk mode auto, mis. `0 */6 * * *`."
    )
    timezone: str = Field(description="Zona waktu jadwal, mis. `Asia/Jakarta`.")
    tahun: int = Field(description="Tahun anggaran yang di-scrape.")
    tender: bool = Field(description="Ikutkan paket tender.")
    nontender: bool = Field(description="Ikutkan paket non-tender.")
    detail: bool = Field(description="Ambil halaman detail tiap paket.")
    limit: int | None = Field(
        default=None, description="Batas jumlah paket (null = tanpa batas)."
    )
    filter_wilayah: str = Field(
        default="",
        description=(
            "Filter wilayah: `jawa` (seluruh Pulau Jawa), nama provinsi "
            "(mis. `jawa barat`, `jabar`, `diy`), atau nama kabupaten/kota "
            "(mis. `bandung`, `kota bandung`, `kabupaten bandung`). "
            "Kosong = semua wilayah."
        ),
        examples=["jawa", "jawa barat", "kota bandung"],
    )
    tanggal_awal: date | None = Field(
        default=None,
        description=(
            "Tanggal awal paket (YYYY-MM-DD), inklusif. Dasar: tanggal mulai "
            "pengumuman; bila tidak ada, tanggal pembuatan. `null` = tanpa batas."
        ),
        examples=["2026-11-10"],
    )
    tanggal_akhir: date | None = Field(
        default=None,
        description=(
            "Tanggal akhir paket (YYYY-MM-DD), inklusif. Dasar: tanggal mulai "
            "pengumuman; bila tidak ada, tanggal pembuatan. `null` = tanpa batas."
        ),
        examples=["2026-12-25"],
    )
    updated_at: datetime | None = None
    updated_by: str | None = Field(
        default=None, description="Username terakhir yang mengubah pengaturan."
    )
    next_run_at: datetime | None = Field(
        default=None,
        description="Jadwal auto-scrape berikutnya (null bila mode manual).",
    )
    scheduler_running: bool = Field(
        default=False, description="Apakah scheduler sedang berjalan."
    )


class ScrapeSettingUpdate(BaseModel):
    """Body untuk ``PUT /api/admin/scrape/settings`` (semua field opsional)."""

    mode: ScrapeMode | None = Field(
        default=None, description="Ubah ke `auto` untuk mengaktifkan jadwal."
    )
    cron: str | None = Field(
        default=None,
        description="Ekspresi cron 5-field, mis. `0 */6 * * *` atau `*/30 * * * *`.",
        examples=["0 */6 * * *"],
    )
    timezone: str | None = Field(
        default=None, description="Zona waktu, mis. `Asia/Jakarta`."
    )
    tahun: int | None = Field(default=None, ge=2000, le=2100)
    tender: bool | None = None
    nontender: bool | None = None
    detail: bool | None = None
    limit: int | None = Field(
        default=None,
        ge=1,
        description="Batas jumlah paket (kirim null untuk menghapus batas).",
    )
    filter_wilayah: str | None = Field(
        default=None,
        description=(
            "Filter wilayah: `jawa`, nama provinsi di Jawa (mis. `jawa barat`), "
            "atau kabupaten/kota di Jawa (mis. `kota bandung`). "
            "Kosong = semua wilayah; nilai di luar Jawa ditolak."
        ),
        examples=["jawa", "jawa timur", "kabupaten bandung"],
    )
    tanggal_awal: date | None = Field(
        default=None,
        description=(
            "Tanggal awal paket (YYYY-MM-DD), inklusif. Kirim `null` untuk "
            "menghapus batas awal."
        ),
        examples=["2026-11-10"],
    )
    tanggal_akhir: date | None = Field(
        default=None,
        description=(
            "Tanggal akhir paket (YYYY-MM-DD), inklusif. Kirim `null` untuk "
            "menghapus batas akhir."
        ),
        examples=["2026-12-25"],
    )
