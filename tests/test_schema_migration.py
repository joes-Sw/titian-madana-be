"""Tes penambahan kolom baru pada database lama (tanpa menghapus data)."""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from app.db.session import ensure_schema


def test_ensure_schema_menambah_kolom_rentang_tanggal(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'lama.db'}")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE scrape_settings ("
                "id INTEGER PRIMARY KEY, mode VARCHAR(16), cron VARCHAR(64))"
            )
        )

    added = ensure_schema(engine)

    assert set(added) == {
        "scrape_settings.tanggal_awal",
        "scrape_settings.tanggal_akhir",
    }
    columns = {
        col["name"] for col in inspect(engine).get_columns("scrape_settings")
    }
    assert {"tanggal_awal", "tanggal_akhir"} <= columns

    # Idempotent: pemanggilan kedua tidak menambah apa pun.
    assert ensure_schema(engine) == []
