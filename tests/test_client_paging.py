"""Tes paginasi daftar SPSE saat server membatasi ukuran halaman."""

from __future__ import annotations

from typing import Any

from app.scraper.client import SpseClient


class FakePagingClient(SpseClient):
    def __init__(self, pages: list[dict[str, Any]]) -> None:
        self.pages = pages
        self.starts: list[int] = []

    def datatable(
        self,
        dt_path: str,
        tahun: int,
        start: int,
        length: int,
        list_path: str,
    ) -> dict[str, Any]:
        self.starts.append(start)
        index = len(self.starts) - 1
        if index < len(self.pages):
            return self.pages[index]
        return {"data": []}


def test_iter_list_tidak_berhenti_saat_server_membatasi_halaman() -> None:
    # Klien meminta 100 baris, tetapi server hanya memberi 28 per halaman.
    page1 = [{"id": str(i)} for i in range(28)]
    page2 = [{"id": str(i)} for i in range(28, 33)]
    client = FakePagingClient(
        [
            {"data": page1, "recordsTotal": 33},
            {"data": page2, "recordsTotal": 33},
        ]
    )

    rows = list(client.iter_list("/dt/lelang", 2026, "/lelang", page_size=100))

    assert len(rows) == 33
    assert client.starts == [0, 28]


def test_iter_list_berhenti_saat_records_total_tercapai() -> None:
    page1 = [{"id": str(i)} for i in range(10)]
    client = FakePagingClient(
        [{"data": page1, "recordsTotal": "10"}]
    )

    rows = list(client.iter_list("/dt/pl", 2026, "/nontender", page_size=100))

    assert len(rows) == 10
    assert client.starts == [0]
