"""Penjadwal scraping otomatis berbasis cron (APScheduler).

Sumber kebenaran pengaturan ada di tabel ``scrape_settings`` (lihat
``app/models/scrape_setting.py``). Default ``mode="manual"`` sehingga tidak
ada job berkala; job hanya dipasang saat user mengubah mode menjadi ``auto``.

Fungsi utama:

- ``run_scrape_job`` : job yang dijalankan scheduler.
- ``apply_setting``  : pasang/lepas job sesuai pengaturan (dipakai saat start
  dan saat user mengubah pengaturan lewat API).
- ``reload_schedule``: muat ulang pengaturan dari DB lalu terapkan.
- ``next_run_at``    : waktu eksekusi otomatis berikutnya (untuk ditampilkan).
"""

from __future__ import annotations

import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import ScrapeSetting
from app.models.scrape_setting import SCRAPE_MODE_AUTO
from app.scraper.service import SCRAPE_LOCK, ScraperService

_scheduler: BackgroundScheduler | None = None
_lock = threading.Lock()
JOB_ID = "auto_scrape"


def build_trigger(cron: str, timezone: str = "Asia/Jakarta") -> CronTrigger:
    """Buat ``CronTrigger`` dari ekspresi cron 5-field.

    Melempar ``ValueError`` bila ekspresi atau zona waktu tidak valid.
    """
    try:
        return CronTrigger.from_crontab(cron, timezone=timezone)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"ekspresi cron tidak valid: {cron!r} ({exc})") from exc


def _load_setting() -> ScrapeSetting | None:
    """Ambil pengaturan scraping dari DB (``None`` bila belum dibuat)."""
    db = SessionLocal()
    try:
        return db.get(ScrapeSetting, 1)
    finally:
        db.close()


def run_scrape_job() -> None:
    """Jalankan scraping untuk job otomatis.

    Dilewati bila masih ada proses scrape lain (lock tidak didapat) atau bila
    mode di database sudah berubah menjadi manual.
    """
    if not SCRAPE_LOCK.acquire(blocking=False):
        logger.warning("scrape job dilewati: masih ada proses scrape berjalan")
        return
    db = SessionLocal()
    try:
        setting = db.get(ScrapeSetting, 1)
        if setting is None or setting.mode != SCRAPE_MODE_AUTO:
            logger.info("scrape job dilewati: mode bukan auto")
            return
        ScraperService(
            db,
            filter_wilayah=setting.filter_wilayah,
            tanggal_awal=setting.tanggal_awal,
            tanggal_akhir=setting.tanggal_akhir,
        ).scrape(
            tahun=setting.tahun,
            tender=setting.tender,
            nontender=setting.nontender,
            detail=setting.detail,
            limit=setting.limit,
        )
    except Exception:  # noqa: BLE001
        logger.exception("scheduled scrape failed")
    finally:
        db.close()
        SCRAPE_LOCK.release()


def _ensure_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(timezone=settings.scrape_timezone)
        _scheduler.start()
        logger.info("scheduler dijalankan (belum tentu ada job auto)")
    return _scheduler


def apply_setting(
    setting: ScrapeSetting | None,
    scheduler: BackgroundScheduler | None = None,
) -> None:
    """Pasang/lepas job auto sesuai ``setting``.

    ``scheduler`` bersifat opsional agar mudah diuji dengan scheduler palsu.
    """
    global _scheduler
    if scheduler is None:
        sched = _ensure_scheduler()
        _scheduler = sched
    else:
        sched = scheduler

    if sched.get_job(JOB_ID) is not None:
        sched.remove_job(JOB_ID)

    if setting is None or setting.mode != SCRAPE_MODE_AUTO:
        logger.info("auto-scrape tidak aktif (mode=manual)")
        return

    trigger = build_trigger(setting.cron, setting.timezone)
    sched.add_job(
        run_scrape_job,
        trigger,
        id=JOB_ID,
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    logger.info(
        f"auto-scrape aktif: cron='{setting.cron}' tz={setting.timezone} "
        f"(tahun={setting.tahun})"
    )


def start_scheduler() -> BackgroundScheduler | None:
    """Mulai scheduler dan terapkan pengaturan yang tersimpan di DB."""
    with _lock:
        sched = _ensure_scheduler()
        apply_setting(_load_setting(), sched)
        return sched


def reload_schedule() -> None:
    """Muat ulang pengaturan dari DB lalu terapkan (dipanggil setelah update)."""
    if not settings.scheduler_enabled:
        logger.info("scheduler dinonaktifkan lewat konfigurasi; auto-scrape dilewati")
        return
    with _lock:
        apply_setting(_load_setting())


def next_run_at() -> datetime | None:
    """Waktu eksekusi otomatis berikutnya, atau ``None`` bila tidak ada."""
    if _scheduler is None:
        return None
    job = _scheduler.get_job(JOB_ID)
    return getattr(job, "next_run_time", None) if job is not None else None


def scheduler_running() -> bool:
    """Apakah scheduler sedang berjalan."""
    return bool(_scheduler is not None and _scheduler.running)


def shutdown_scheduler() -> None:
    global _scheduler
    with _lock:
        if _scheduler is not None:
            _scheduler.shutdown(wait=False)
            _scheduler = None
            logger.info("scheduler dimatikan")
