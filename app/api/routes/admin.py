from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.security import ROLE_MANAGER, ROLE_SUPERADMIN
from app.db.session import get_db
from app.models import ScrapeRun, ScrapeSetting
from app.models.scrape_setting import (
    DEFAULT_SCRAPE_CRON,
    DEFAULT_SCRAPE_TIMEZONE,
    SCRAPE_MODE_MANUAL,
)
from app.scheduler.jobs import (
    build_trigger,
    next_run_at,
    reload_schedule,
    scheduler_running,
)
from app.schemas import ScrapeRunOut, ScrapeSettingOut, ScrapeSettingUpdate
from app.scraper import wilayah as wilayah_filter
from app.scraper.service import SCRAPE_LOCK, ScraperService

router = APIRouter(prefix="/admin", tags=["admin"])


def _get_or_create_setting(db: Session) -> ScrapeSetting:
    """Ambil baris pengaturan scraping, buat default (manual) bila belum ada."""
    setting = db.get(ScrapeSetting, 1)
    if setting is None:
        setting = ScrapeSetting(
            id=1,
            mode=SCRAPE_MODE_MANUAL,
            cron=DEFAULT_SCRAPE_CRON,
            timezone=DEFAULT_SCRAPE_TIMEZONE,
            tahun=settings.tahun,
            tender=True,
            nontender=True,
            detail=True,
            filter_wilayah="",
        )
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def _serialize(setting: ScrapeSetting) -> ScrapeSettingOut:
    """Gabungkan data pengaturan dengan status jadwal berjalan."""
    return ScrapeSettingOut(
        mode=setting.mode,
        cron=setting.cron,
        timezone=setting.timezone,
        tahun=setting.tahun,
        tender=setting.tender,
        nontender=setting.nontender,
        detail=setting.detail,
        limit=setting.limit,
        filter_wilayah=setting.filter_wilayah,
        updated_at=setting.updated_at,
        updated_by=setting.updated_by,
        next_run_at=next_run_at(),
        scheduler_running=scheduler_running(),
    )


@router.post(
    "/scrape",
    response_model=ScrapeRunOut,
    summary="Jalankan scrape manual",
    responses={
        401: {"description": "Belum login / token tidak valid"},
        403: {"description": "Role tidak diizinkan (hanya superadmin & manager)"},
        409: {"description": "Scrape lain sedang berjalan"},
    },
)
def trigger_scrape(
    db: Session = Depends(get_db),
    _: object = Depends(require_roles(ROLE_SUPERADMIN, ROLE_MANAGER)),
    tahun: int | None = Query(
        default=None, description="Tahun anggaran (default dari pengaturan user)"
    ),
    tender: bool | None = Query(default=None, description="Ikutkan paket tender"),
    nontender: bool | None = Query(default=None, description="Ikutkan paket non-tender"),
    detail: bool | None = Query(default=None, description="Ambil halaman detail"),
    limit: int | None = Query(default=None, description="Batasi jumlah paket (uji coba)"),
    filter_wilayah: str | None = Query(
        default=None,
        description=(
            "Filter wilayah: jawa, nama provinsi Jawa (mis. jawa barat), "
            "atau kabupaten/kota Jawa (mis. kota bandung). "
            "Default dari pengaturan user."
        ),
    ),
) -> ScrapeRun:
    """Trigger scraping SPSE secara manual.

    Nilai parameter yang tidak diisi akan memakai **pengaturan user** yang
    tersimpan (lihat ``GET/PUT /api/admin/scrape/settings``). Hanya dapat
    diakses role **superadmin** dan **manager**. Diblokir dengan HTTP 409 bila
    ada proses scrape lain yang masih berjalan.
    """
    setting = _get_or_create_setting(db)
    tahun = setting.tahun if tahun is None else tahun
    tender = setting.tender if tender is None else tender
    nontender = setting.nontender if nontender is None else nontender
    detail = setting.detail if detail is None else detail
    limit = setting.limit if limit is None else limit
    wilayah = setting.filter_wilayah if filter_wilayah is None else filter_wilayah

    if not SCRAPE_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Scrape sedang berjalan")
    try:
        service = ScraperService(db, filter_wilayah=wilayah)
        return service.scrape(
            tahun=tahun, tender=tender, nontender=nontender, detail=detail, limit=limit
        )
    finally:
        SCRAPE_LOCK.release()


@router.get(
    "/scrape/settings",
    response_model=ScrapeSettingOut,
    summary="Lihat pengaturan scraping",
    responses={401: {"description": "Belum login / token tidak valid"}},
)
def get_scrape_settings(
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
) -> ScrapeSettingOut:
    """Ambil pengaturan scraping saat ini (mode, cron, opsi, jadwal berikutnya)."""
    return _serialize(_get_or_create_setting(db))


@router.put(
    "/scrape/settings",
    response_model=ScrapeSettingOut,
    summary="Ubah pengaturan scraping",
    responses={
        401: {"description": "Belum login / token tidak valid"},
        403: {"description": "Role tidak diizinkan (hanya superadmin & manager)"},
        422: {"description": "Cron / wilayah tidak valid"},
    },
)
def update_scrape_settings(
    payload: ScrapeSettingUpdate,
    db: Session = Depends(get_db),
    user: object = Depends(require_roles(ROLE_SUPERADMIN, ROLE_MANAGER)),
) -> ScrapeSettingOut:
    """Ubah pengaturan scraping lalu terapkan ulang jadwal.

    Kirim ``{"mode": "auto", "cron": "0 */6 * * *"}`` untuk mengaktifkan
    scraping berkala, atau ``{"mode": "manual"}`` untuk mematikannya. Perubahan
    langsung diterapkan tanpa restart aplikasi.
    """
    setting = _get_or_create_setting(db)
    data = payload.model_dump(exclude_unset=True)

    # Null untuk field non-nullable diabaikan; limit boleh null (menghapus batas).
    for key, value in data.items():
        if value is None and key != "limit":
            continue
        setattr(setting, key, value)

    try:
        build_trigger(setting.cron, setting.timezone)
        # Validasi sekaligus simpan bentuk baku (mis. "Jabar" -> "jawa barat").
        setting.filter_wilayah = wilayah_filter.kanonik(setting.filter_wilayah)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    setting.updated_by = getattr(user, "username", None)
    db.commit()
    db.refresh(setting)
    reload_schedule()
    return _serialize(setting)


@router.get(
    "/scrape/runs",
    response_model=list[ScrapeRunOut],
    summary="Riwayat scrape",
    responses={401: {"description": "Belum login / token tidak valid"}},
)
def list_scrape_runs(
    db: Session = Depends(get_db),
    _: object = Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=200),
) -> list[ScrapeRun]:
    """Daftar riwayat scrape terbaru.

    Dapat diakses oleh semua role yang sudah login (superadmin, manager,
    marketing).
    """
    stmt = select(ScrapeRun).order_by(ScrapeRun.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())
