"""Koneksi database.

Untuk SQLite, setiap koneksi disetel ke mode **WAL** (Write-Ahead Logging)
supaya pembaca (endpoint GET) tidak pernah terkunci saat proses scraping
sedang menulis. Tanpa WAL, request seperti ``GET /api/tenders`` bisa gagal
dengan ``sqlite3.OperationalError: database is locked`` (HTTP 500) ketika
scraper memegang kunci tulis.
"""

from collections.abc import Generator

from loguru import logger
from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# Berapa lama (ms) sebuah operasi menunggu bila database sedang dikunci
# sebelum menyerah. WAL membuat ini jarang terpakai, tapi tetap berguna
# saat terjadi checkpoint.
SQLITE_BUSY_TIMEOUT_MS = 10_000


def install_sqlite_pragmas(target: Engine) -> None:
    """Pasang PRAGMA yang membuat SQLite aman untuk akses bersamaan."""

    @event.listens_for(target, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        try:
            # WAL: penulis dan pembaca tidak saling memblokir.
            # (Untuk database in-memory, SQLite mengembalikan "memory".)
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
            # Aman dipakai bersama WAL dan lebih cepat daripada FULL.
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


def build_engine(database_url: str) -> Engine:
    """Buat engine SQLAlchemy; SQLite otomatis memakai PRAGMA yang aman."""
    is_sqlite = database_url.startswith("sqlite")
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False} if is_sqlite else {},
        future=True,
        pool_pre_ping=True,
    )
    if is_sqlite:
        install_sqlite_pragmas(engine)
    return engine


engine = build_engine(settings.database_url)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Kolom yang ditambahkan setelah tabelnya sudah terlanjur dibuat. Perubahan
# model saja tidak cukup: ``create_all`` tidak mengubah tabel lama, sehingga
# database yang sudah ada (mis. volume Postgres rekan tim) akan error
# "column does not exist". Daftar ini dipakai untuk ALTER TABLE otomatis.
_KOLOM_TAMBAHAN: dict[str, dict[str, str]] = {
    "scrape_settings": {
        "tanggal_awal": "DATE",
        "tanggal_akhir": "DATE",
    },
}


def ensure_schema(target: Engine | None = None) -> list[str]:
    """Tambahkan kolom baru yang belum ada pada tabel lama.

    Aman dipanggil berulang kali dan berlaku untuk SQLite maupun PostgreSQL.
    Mengembalikan daftar ``tabel.kolom`` yang baru ditambahkan.
    """
    engine_ = target if target is not None else engine
    inspector = inspect(engine_)
    tables = set(inspector.get_table_names())
    added: list[str] = []

    for table, columns in _KOLOM_TAMBAHAN.items():
        if table not in tables:
            continue
        existing = {col["name"] for col in inspector.get_columns(table)}
        for name, sql_type in columns.items():
            if name in existing:
                continue
            with engine_.begin() as conn:
                conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")
                )
            added.append(f"{table}.{name}")
            logger.info(f"kolom baru ditambahkan: {table}.{name}")

    return added


def init_db() -> None:
    from app.db.base import Base
    from app import models  # noqa: F401  (register models on Base)

    Base.metadata.create_all(bind=engine)
    ensure_schema()
