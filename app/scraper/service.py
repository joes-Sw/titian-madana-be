from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

from loguru import logger
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Pemenang, ScrapeRun, SppjKontrak, Tender
from app.scraper import endpoints as ep
from app.scraper import parser
from app.scraper import wilayah as wilayah_filter
from app.scraper.client import SpseClient

SCRAPE_LOCK = threading.Lock()


class ScraperService:
    def __init__(
        self,
        db: Session,
        client: SpseClient | None = None,
        filter_wilayah: str | None = None,
    ) -> None:
        self.db = db
        self.client = client or SpseClient()
        # Parameter eksplisit (dari pengaturan user) menang atas config global.
        value = settings.filter_wilayah if filter_wilayah is None else filter_wilayah
        self.filter_wilayah = (value or "").strip().lower()
        if self.filter_wilayah:
            # validasi lebih awal supaya salah konfigurasi langsung ketahuan
            wilayah_filter.cocok(None, self.filter_wilayah)

    def _upsert_tender(self, data: dict[str, Any]) -> tuple[Tender, bool]:
        tender = self.db.get(Tender, data["id"])
        is_new = tender is None
        if tender is None:
            tender = Tender(id=data["id"])
            self.db.add(tender)
        self._apply(tender, data)
        return tender, is_new

    @staticmethod
    def _apply(obj: Any, data: dict[str, Any]) -> None:
        for key, value in data.items():
            if key == "id" or value is None:
                continue
            if hasattr(obj, key):
                setattr(obj, key, value)

    def _fetch_pemenang(
        self, tender_id: str, jenis: str
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Ambil data pemenang & kontrak (fase jaringan, tanpa menulis DB)."""
        if jenis == "tender":
            pemenang_path = ep.pemenang(tender_id)
            kontrak_path = ep.pemenang_berkontrak(tender_id)
            referer = ep.LELANG_LIST
        else:
            pemenang_path = ep.pemenang_nontender(tender_id)
            kontrak_path = ep.pemenang_berkontrak_nontender(tender_id)
            referer = ep.NONTENDER_LIST

        pemenang_rows: list[dict[str, Any]] = []
        sppj_rows: list[dict[str, Any]] = []

        html = self.client.html(pemenang_path, referer)
        if html:
            pemenang_rows = list(parser.parse_pemenang(html))

        html = self.client.html(kontrak_path, referer)
        if html:
            sppj_rows = list(parser.parse_sppj(html))

        return pemenang_rows, sppj_rows

    def _write_pemenang(
        self,
        tender: Tender,
        pemenang_rows: list[dict[str, Any]],
        sppj_rows: list[dict[str, Any]],
    ) -> None:
        """Terapkan hasil jaringan ke DB (fase tulis, tanpa I/O jaringan)."""
        self.db.execute(
            delete(Pemenang).where(Pemenang.tender_id == tender.id)
        )
        self.db.execute(
            delete(SppjKontrak).where(SppjKontrak.tender_id == tender.id)
        )

        for item in pemenang_rows:
            self.db.add(Pemenang(tender_id=tender.id, **item))

        for item in sppj_rows:
            self.db.add(SppjKontrak(tender_id=tender.id, **item))

    def _detail_page(self, tender_id: str, jenis: str) -> tuple[str, str | None]:
        """Ambil halaman detail paket; kembalikan (path, html)."""
        if jenis == "tender":
            detail_path = ep.pengumumanlelang(tender_id)
            referer = ep.LELANG_LIST
        else:
            detail_path = ep.pengumumanpl(tender_id)
            referer = ep.NONTENDER_LIST
        return detail_path, self.client.html(detail_path, referer)

    def _enrich(
        self,
        tender: Tender,
        jenis: str,
        detail: tuple[str, str | None] | None = None,
    ) -> None:
        if jenis == "tender":
            jadwal_path = ep.jadwal_tender(tender.id)
            referer = ep.LELANG_LIST
        else:
            jadwal_path = ep.jadwal_nontender(tender.id)
            referer = ep.NONTENDER_LIST

        # ===== FASE 1: JARINGAN =====
        # Semua request HTTP diselesaikan lebih dulu supaya transaksi tulis
        # tidak ditahan lama. Request bisa butuh sampai 60 detik per panggilan
        # (ditambah retry); bila transaksi tulis ikut menunggu, proses lain
        # yang membaca DB akan kena "database is locked".
        if detail is None:
            detail_path, html = self._detail_page(tender.id, jenis)
        else:
            detail_path, html = detail

        jadwal_html = self.client.html(jadwal_path, referer)
        pemenang_rows, sppj_rows = self._fetch_pemenang(tender.id, jenis)

        # ===== FASE 2: TULIS (cepat, tanpa I/O jaringan) =====
        if html:
            self._apply(tender, parser.parse_detail(html))
        tender.url = f"{settings.base_url}{detail_path}"

        if jadwal_html:
            tahapan, flat = parser.parse_jadwal(jadwal_html)
            self._apply(tender, flat)
            tender.raw_jadwal = parser.dumps_tahapan(tahapan)

        # Paket tender maupun nontender punya halaman pemenang sendiri
        # (/evaluasi/... dan /evaluasinontender/...).
        self._write_pemenang(tender, pemenang_rows, sppj_rows)

    def _scrape_list(
        self,
        tahun: int,
        jenis: str,
        detail: bool,
        run: ScrapeRun,
        limit: int | None = None,
    ) -> None:
        if jenis == "tender":
            dt_path = ep.DT_LELANG
            list_path = ep.LELANG_LIST
            row_parser = parser.parse_list_row_tender
        else:
            dt_path = ep.DT_PL
            list_path = ep.NONTENDER_LIST
            row_parser = parser.parse_list_row_nontender

        count = 0
        skipped = 0
        for row in self.client.iter_list(dt_path, tahun, list_path):
            if limit is not None and count >= limit:
                break
            try:
                base = row_parser(row)
                detail_page: tuple[str, str | None] | None = None

                if self.filter_wilayah:
                    if not detail:
                        raise RuntimeError(
                            "filter_wilayah membutuhkan pengambilan detail "
                            "(scrape_detail=False tidak didukung)"
                        )
                    detail_page = self._detail_page(base["id"], jenis)
                    html = detail_page[1]
                    lokasi = parser.parse_detail(html).get("lokasi") if html else None
                    if not wilayah_filter.cocok(lokasi, self.filter_wilayah):
                        skipped += 1
                        logger.info(
                            f"lewati (di luar {self.filter_wilayah}): {jenis} "
                            f"{base['id']} | {lokasi}"
                        )
                        continue

                tender, is_new = self._upsert_tender(base)
                if detail:
                    self._enrich(tender, jenis, detail_page)
                self.db.commit()

                count += 1
                run.records_found += 1
                if is_new:
                    run.records_new += 1
                else:
                    run.records_updated += 1
            except Exception as exc:  # noqa: BLE001
                self.db.rollback()
                logger.warning(f"failed on {jenis} row {row[:1]}: {exc}")
            if count and count % 10 == 0:
                self.db.add(run)
                self.db.commit()

        if self.filter_wilayah:
            logger.info(
                f"{jenis}: {skipped} paket dilewati karena di luar "
                f"wilayah={self.filter_wilayah}"
            )

    def scrape(
        self,
        tahun: int | None = None,
        tender: bool | None = None,
        nontender: bool | None = None,
        detail: bool | None = None,
        limit: int | None = None,
    ) -> ScrapeRun:
        tahun = tahun or settings.tahun
        tender = settings.scrape_tender if tender is None else tender
        nontender = settings.scrape_nontender if nontender is None else nontender
        detail = settings.scrape_detail if detail is None else detail

        scope = ",".join(
            filter(
                None,
                [
                    "tender" if tender else None,
                    "nontender" if nontender else None,
                ],
            )
        )
        run = ScrapeRun(
            started_at=datetime.now(),
            tahun=str(tahun),
            jenis_paket=scope,
            status="running",
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        logger.info(f"scrape start: tahun={tahun} scope={scope} detail={detail}")
        try:
            if tender:
                self._scrape_list(tahun, "tender", detail, run, limit)
            if nontender:
                self._scrape_list(tahun, "nontender", detail, run, limit)
            run.status = "success"
        except Exception as exc:  # noqa: BLE001
            logger.exception("scrape failed")
            run.status = "failed"
            run.error = str(exc)
        finally:
            run.finished_at = datetime.now()
            self.db.add(run)
            self.db.commit()
            self.db.refresh(run)

        logger.info(
            f"scrape done: status={run.status} found={run.records_found} "
            f"new={run.records_new} updated={run.records_updated}"
        )
        return run
