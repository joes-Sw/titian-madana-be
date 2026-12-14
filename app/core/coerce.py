"""Konversi nilai "kotor" yang mungkin ada di database.

Database hasil import Excel/CSV lama bisa berisi angka dalam teks
(``"Rp 1.234.567.000"``), tanggal non-ISO (``"09/09/2026"``), atau ID berupa
angka. Tanpa toleransi, nilai seperti itu membuat endpoint mengembalikan
HTTP 500 (``ResponseValidationError`` / ``TypeError``).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

_SKIP_WORDS = ("belum", "tidak")
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_INVALID_DATE_RE = re.compile(r"^0{4}[-/]0{2}[-/]0{2}")

_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
)


def to_float_or_none(value: Any) -> float | None:
    """Ubah angka/teks berformat uang menjadi ``float``; None bila gagal.

    Teks diurai dengan konvensi Indonesia: titik = pemisah ribuan,
    koma = pemisah desimal (``"1.234.567,89"`` -> ``1234567.89``).
    """
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float, Decimal)):
        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            return None

    text = str(value).strip()
    if not text:
        return None

    low = text.lower()
    if any(word in low for word in _SKIP_WORDS):
        return None

    cleaned = re.sub(r"(?i)rp", "", text)
    cleaned = re.sub(r"[\s\u00a0]", "", cleaned)
    if "," in cleaned and "." in cleaned:
        # Format Inggris "1,234.56" (koma ribuan) vs Indonesia "1.234,56".
        after_dot = len(cleaned) - cleaned.rfind(".") - 1
        if cleaned.rfind(",") < cleaned.rfind(".") and after_dot in (1, 2):
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    elif cleaned.count(".") > 1:
        # "1.234.567" -> titik sebagai pemisah ribuan.
        cleaned = cleaned.replace(".", "")
    elif cleaned.count(".") == 1:
        head, _, tail = cleaned.rpartition(".")
        # "1.234" -> ribuan, tetapi "1234.56" -> desimal.
        if len(tail) == 3 and head.lstrip("-").isdigit():
            cleaned = head + tail

    match = _NUMBER_RE.search(cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def to_datetime_or_none(value: Any) -> datetime | None:
    """Ubah tanggal ISO/umum menjadi ``datetime``; None bila tidak dikenali."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)

    text = str(value).strip()
    if not text or _INVALID_DATE_RE.match(text):
        return None

    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        pass

    normalized = re.sub(r"\s+", " ", text)
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(normalized, fmt)
        except ValueError:
            continue
    return None
