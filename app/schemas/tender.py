from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.coerce import to_datetime_or_none, to_float_or_none

# Database lama (mis. hasil import Excel) bisa menyimpan ID/angka sebagai
# numerik. ``coerce_numbers_to_str`` membuat kolom teks tetap lolos validasi
# alih-alih memicu HTTP 500.
_TOLERANT = ConfigDict(from_attributes=True, coerce_numbers_to_str=True)


class PemenangOut(BaseModel):
    model_config = _TOLERANT

    id: int
    nama_penyedia: str | None = None
    alamat: str | None = None
    npwp: str | None = None
    harga_penawaran: float | None = None
    harga_terkoreksi: float | None = None
    harga_negosiasi: float | None = None

    @field_validator(
        "harga_penawaran", "harga_terkoreksi", "harga_negosiasi", mode="before"
    )
    @classmethod
    def _coerce_harga(cls, value: Any) -> float | None:
        return to_float_or_none(value)


class SppjOut(BaseModel):
    model_config = _TOLERANT

    id: int
    nama_penyedia: str | None = None
    alamat: str | None = None
    npwp: str | None = None
    nilai_kontrak: float | None = None
    nilai_pdn: float | None = None
    nilai_umk: float | None = None
    status_kontrak: str | None = None

    @field_validator("nilai_kontrak", "nilai_pdn", "nilai_umk", mode="before")
    @classmethod
    def _coerce_nilai(cls, value: Any) -> float | None:
        return to_float_or_none(value)


class TenderOut(BaseModel):
    model_config = _TOLERANT

    id: str
    jenis_paket: str | None = None
    judul: str | None = None
    instansi: str | None = None
    satuan_kerja: str | None = None
    jenis_pengadaan: str | None = None
    metode_pemilihan: str | None = None
    metode_evaluasi: str | None = None
    kualifikasi: str | None = None
    tahun_anggaran: str | None = None
    kode_rup: str | None = None
    sumber_dana: str | None = None
    jenis_kontrak: str | None = None
    lokasi: str | None = None
    nilai_pagu: float | None = None
    nilai_hps: float | None = None
    status_tahap: str | None = None
    versi_spse: str | None = None
    tgl_pembuatan: datetime | None = None
    tgl_mulai_pengumuman: datetime | None = None
    tgl_selesai_pengumuman: datetime | None = None
    tgl_mulai_sanggah: datetime | None = None
    tgl_selesai_sanggah: datetime | None = None
    url: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("nilai_pagu", "nilai_hps", mode="before")
    @classmethod
    def _coerce_nilai(cls, value: Any) -> float | None:
        return to_float_or_none(value)

    @field_validator(
        "tgl_pembuatan",
        "tgl_mulai_pengumuman",
        "tgl_selesai_pengumuman",
        "tgl_mulai_sanggah",
        "tgl_selesai_sanggah",
        "created_at",
        "updated_at",
        mode="before",
    )
    @classmethod
    def _coerce_tanggal(cls, value: Any) -> datetime | None:
        return to_datetime_or_none(value)


class TenderDetailOut(TenderOut):
    pemenang: list[PemenangOut] = []
    sppj: list[SppjOut] = []


class TenderListOut(BaseModel):
    total: int
    page: int
    size: int
    items: list[TenderOut]


class ScrapeRunOut(BaseModel):
    model_config = _TOLERANT

    id: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    tahun: str | None = None
    jenis_paket: str | None = None
    status: str | None = None
    records_found: int = 0
    records_new: int = 0
    records_updated: int = 0
    error: str | None = None

    @field_validator("started_at", "finished_at", mode="before")
    @classmethod
    def _coerce_tanggal(cls, value: Any) -> datetime | None:
        return to_datetime_or_none(value)

    @field_validator("records_found", "records_new", "records_updated", mode="before")
    @classmethod
    def _coerce_angka(cls, value: Any) -> int:
        angka = to_float_or_none(value)
        return int(angka) if angka is not None else 0


class StatsOut(BaseModel):
    total: int
    total_tender: int
    total_nontender: int
    total_pemenang: int
    total_kontrak: int
    by_status: dict[str, int]
    by_jenis_pengadaan: dict[str, int]
    by_tahun: dict[str, int]
