from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import SafeDateTime

# Mode scraping:
# - ``manual``: tidak ada scraping otomatis, hanya lewat endpoint manual.
# - ``auto``: dijalankan berkala mengikuti ekspresi cron.
SCRAPE_MODE_MANUAL = "manual"
SCRAPE_MODE_AUTO = "auto"
SCRAPE_MODES: tuple[str, ...] = (SCRAPE_MODE_MANUAL, SCRAPE_MODE_AUTO)

# Default jadwal otomatis: setiap 6 jam (cron 5-field).
DEFAULT_SCRAPE_CRON = "0 */6 * * *"
DEFAULT_SCRAPE_TIMEZONE = "Asia/Jakarta"


class ScrapeSetting(Base):
    """Pengaturan scraping berkala yang dapat diubah user (tabel satu baris, id=1).

    Default ``mode="manual"`` sehingga aplikasi **tidak** melakukan scraping
    otomatis sampai user mengubah mode menjadi ``auto`` dan mengisi ``cron``.
    """

    __tablename__ = "scrape_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mode: Mapped[str] = mapped_column(
        String(16), default=SCRAPE_MODE_MANUAL, index=True
    )
    cron: Mapped[str] = mapped_column(String(64), default=DEFAULT_SCRAPE_CRON)
    timezone: Mapped[str] = mapped_column(
        String(64), default=DEFAULT_SCRAPE_TIMEZONE
    )
    tahun: Mapped[int] = mapped_column(Integer, default=2026)
    tender: Mapped[bool] = mapped_column(Boolean, default=True)
    nontender: Mapped[bool] = mapped_column(Boolean, default=True)
    detail: Mapped[bool] = mapped_column(Boolean, default=True)
    limit: Mapped[int | None] = mapped_column(Integer)
    filter_wilayah: Mapped[str] = mapped_column(String(32), default="")
    # Rentang tanggal paket (inklusif). None = tanpa batas.
    tanggal_awal: Mapped[date | None] = mapped_column(Date)
    tanggal_akhir: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(
        SafeDateTime, server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(String(64))
