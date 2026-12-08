"""Seeding akun dummy untuk keperluan uji coba login.

Dipanggil otomatis saat aplikasi start (lihat ``app/main.py``) dan bisa juga
dijalankan manual lewat ``python -m scripts.seed_users``.

PENTING: Password default di bawah hanya untuk development. Ganti sebelum
deploy ke production.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    ROLE_MANAGER,
    ROLE_MARKETING,
    ROLE_SUPERADMIN,
    hash_password,
)
from app.models import ScrapeSetting, User
from app.models.scrape_setting import SCRAPE_MODE_MANUAL

# Daftar akun dummy: satu untuk tiap role.
DEFAULT_USERS: tuple[dict[str, str], ...] = (
    {
        "username": "superadmin",
        "password": "Superadmin#123",
        "role": ROLE_SUPERADMIN,
        "full_name": "Super Admin",
    },
    {
        "username": "manager",
        "password": "Manager#123",
        "role": ROLE_MANAGER,
        "full_name": "Manager Operasional",
    },
    {
        "username": "marketing",
        "password": "Marketing#123",
        "role": ROLE_MARKETING,
        "full_name": "Marketing",
    },
)


def seed_default_users(db: Session) -> list[str]:
    """Buat akun dummy yang belum ada. Bersifat idempotent.

    Akun yang sudah ada (berdasarkan ``username``) tidak akan ditimpa, sehingga
    aman dipanggil berulang kali. Mengembalikan daftar username yang baru dibuat.
    """
    created: list[str] = []
    for item in DEFAULT_USERS:
        exists = db.scalar(select(User).where(User.username == item["username"]))
        if exists is not None:
            continue
        db.add(
            User(
                username=item["username"],
                hashed_password=hash_password(item["password"]),
                role=item["role"],
                full_name=item["full_name"],
                is_active=True,
            )
        )
        created.append(item["username"])
    if created:
        db.commit()
    return created


def seed_default_scrape_setting(db: Session) -> bool:
    """Buat baris pengaturan scraping default bila belum ada.

    Default ``mode="manual"``: aplikasi tidak melakukan scraping otomatis
    sampai user mengubahnya menjadi ``auto``. Bersifat idempotent; mengembalikan
    ``True`` bila baris baru dibuat.
    """
    if db.get(ScrapeSetting, 1) is not None:
        return False
    db.add(
        ScrapeSetting(
            id=1,
            mode=SCRAPE_MODE_MANUAL,
            cron=settings.scrape_cron,
            timezone=settings.scrape_timezone,
            tahun=settings.tahun,
            tender=True,
            nontender=True,
            detail=True,
            filter_wilayah="",
        )
    )
    db.commit()
    return True
