"""Tipe kolom SQLAlchemy yang tahan terhadap data kotor.

Tipe bawaan SQLAlchemy melempar error ketika kolom SQLite berisi nilai yang
tidak sesuai, mis. ``"Rp 1.000.000"`` di kolom Numeric atau ``"09/09/2026"``
di kolom DateTime (hasil import Excel/CSV lama). Error itu muncul sebagai
HTTP 500 saat endpoint membaca tabel.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import DateTime, Numeric
from sqlalchemy.dialects.sqlite.base import SQLiteDialect

from app.core.coerce import to_datetime_or_none, to_float_or_none


class SafeNumeric(Numeric):
    """``Numeric`` yang mengubah nilai kotor menjadi float atau NULL."""

    cache_ok = True

    def bind_processor(self, dialect: Any):  # noqa: ANN201
        def process(value: Any) -> float | None:
            return to_float_or_none(value)

        return process

    def result_processor(self, dialect: Any, coltype: Any):  # noqa: ANN201
        def process(value: Any) -> float | None:
            return to_float_or_none(value)

        return process


class SafeDateTime(DateTime):
    """``DateTime`` yang menerima format tanggal umum dan tidak pernah 500."""

    cache_ok = True

    # Format yang sama dengan tipe DateTime bawaan untuk SQLite.
    _FORMAT = "%Y-%m-%d %H:%M:%S.%f"

    def bind_processor(self, dialect: Any):  # noqa: ANN201
        def process(value: Any) -> str | None:
            parsed = to_datetime_or_none(value)
            return None if parsed is None else parsed.strftime(self._FORMAT)

        return process

    def result_processor(self, dialect: Any, coltype: Any):  # noqa: ANN201
        def process(value: Any):  # noqa: ANN201
            return to_datetime_or_none(value)

        return process


def _register_safe_datetime_for_sqlite() -> None:
    """Daftarkan ``SafeDateTime`` agar tidak diganti DATETIME bawaan SQLite.

    SQLAlchemy mencari tipe lewat ``dialect.colspecs`` berdasarkan MRO. Setiap
    subclass ``DateTime`` otomatis dipetakan ke ``sqlalchemy.dialects.sqlite.
    base.DATETIME`` yang melempar ``ValueError`` untuk tanggal non-ISO. Dialek
    SQLite yang benar-benar dipakai engine ``sqlite://`` adalah
    ``SQLiteDialect_pysqlite`` yang punya salinan ``colspecs`` sendiri, jadi
    pendaftaran harus dilakukan pada kedua kelas dialek.
    """

    from sqlalchemy.dialects.sqlite.base import SQLiteDialect

    dialect_classes = [SQLiteDialect]
    try:
        from sqlalchemy.dialects.sqlite.pysqlite import SQLiteDialect_pysqlite
    except ImportError:  # pragma: no cover - driver pysqlite tidak terpasang
        pass
    else:
        dialect_classes.append(SQLiteDialect_pysqlite)

    for dialect_cls in dialect_classes:
        # Salin dulu agar tidak mengubah dict bersama antar kelas dialek.
        dialect_cls.colspecs = {
            **dialect_cls.colspecs,
            SafeDateTime: SafeDateTime,
        }


_register_safe_datetime_for_sqlite()
