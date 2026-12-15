from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (register models on Base)
from app.core.seed import seed_default_scrape_setting, seed_default_users
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import ScrapeRun, ScrapeSetting
from app.models.scrape_setting import SCRAPE_MODE_AUTO, SCRAPE_MODE_MANUAL
from app.scheduler.jobs import JOB_ID, apply_setting, build_trigger

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    future=True,
)
TestingSessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, future=True
)


def _override_get_db() -> Generator:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        seed_default_users(db)
        seed_default_scrape_setting(db)

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def _token(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Pengaturan default --------------------------------------------------


def test_default_mode_is_manual(client: TestClient) -> None:
    with TestingSessionLocal() as db:
        setting = db.get(ScrapeSetting, 1)
    assert setting is not None
    assert setting.mode == SCRAPE_MODE_MANUAL
    assert setting.cron == "0 */6 * * *"
    assert setting.timezone == "Asia/Jakarta"


# --- Validasi cron -------------------------------------------------------


@pytest.mark.parametrize("cron", ["0 */6 * * *", "*/15 * * * *", "0 9 * * 1-5"])
def test_build_trigger_accepts_valid_cron(cron: str) -> None:
    assert build_trigger(cron) is not None


@pytest.mark.parametrize("cron", ["", "bukan cron", "0 0 * *", "60 * * * *"])
def test_build_trigger_rejects_invalid_cron(cron: str) -> None:
    with pytest.raises(ValueError):
        build_trigger(cron)


# --- Penjadwalan ---------------------------------------------------------


def _setting(mode: str) -> ScrapeSetting:
    return ScrapeSetting(
        id=1,
        mode=mode,
        cron="0 */6 * * *",
        timezone="Asia/Jakarta",
        tahun=2026,
        tender=True,
        nontender=True,
        detail=True,
        filter_wilayah="",
    )


def test_apply_setting_manual_has_no_job() -> None:
    scheduler = BackgroundScheduler()
    scheduler.start()
    try:
        apply_setting(_setting(SCRAPE_MODE_MANUAL), scheduler)
        assert scheduler.get_job(JOB_ID) is None
    finally:
        scheduler.shutdown(wait=False)


def test_apply_setting_auto_registers_and_removes_job() -> None:
    scheduler = BackgroundScheduler()
    scheduler.start()
    try:
        setting = _setting(SCRAPE_MODE_AUTO)
        apply_setting(setting, scheduler)
        assert scheduler.get_job(JOB_ID) is not None

        # Beralih ke manual harus melepas job.
        setting.mode = SCRAPE_MODE_MANUAL
        apply_setting(setting, scheduler)
        assert scheduler.get_job(JOB_ID) is None
    finally:
        scheduler.shutdown(wait=False)


# --- API pengaturan ------------------------------------------------------


def test_settings_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/admin/scrape/settings").status_code == 401


def test_settings_default_is_manual(client: TestClient) -> None:
    token = _token(client, "marketing", "Marketing#123")
    response = client.get("/api/admin/scrape/settings", headers=_auth(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "manual"
    assert body["next_run_at"] is None
    assert body["cron_human"] == (
        "Setiap 6 jam (00:00, 06:00, 12:00, 18:00 WIB)"
    )


def test_settings_update_forbidden_for_marketing(client: TestClient) -> None:
    token = _token(client, "marketing", "Marketing#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"mode": "auto"},
        headers=_auth(token),
    )
    assert response.status_code == 403


def test_settings_update_by_superadmin(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"mode": "auto", "cron": "*/30 * * * *", "tahun": 2025},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "auto"
    assert body["cron"] == "*/30 * * * *"
    assert body["tahun"] == 2025
    assert body["updated_by"] == "superadmin"


def test_settings_update_invalid_cron_rejected(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"mode": "auto", "cron": "bukan cron"},
        headers=_auth(token),
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("payload", "cron", "cron_human"),
    [
        (
            {"frekuensi": "jam", "setiap": 6},
            "0 */6 * * *",
            "Setiap 6 jam (00:00, 06:00, 12:00, 18:00 WIB)",
        ),
        (
            {"frekuensi": "menit", "setiap": 30},
            "*/30 * * * *",
            "Setiap 30 menit",
        ),
        (
            {"frekuensi": "harian", "jam": "01:00"},
            "0 1 * * *",
            "Setiap hari pukul 01:00 WIB",
        ),
        (
            {"frekuensi": "mingguan", "hari": "senin-jumat", "jam": "09:30"},
            "30 9 * * 1-5",
            "Setiap Senin–Jumat pukul 09:30 WIB",
        ),
        (
            {"frekuensi": "bulanan", "tanggal": 1, "jam": "00:00"},
            "0 0 1 * *",
            "Setiap tanggal 1 pukul 00:00 WIB",
        ),
    ],
)
def test_settings_jadwal_ramah_pengguna_mengaktifkan_auto(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, object],
    cron: str,
    cron_human: str,
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")

    response = client.put(
        "/api/admin/scrape/settings", json=payload, headers=_auth(token)
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "auto"
    assert body["cron"] == cron
    assert body["cron_human"] == cron_human


def test_settings_jadwal_kustom_tetap_dukung_cron_mentah(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"frekuensi": "kustom", "cron": "15 7 * * 0"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["cron"] == "15 7 * * 0"
    assert body["cron_human"] == "Setiap Minggu pukul 07:15 WIB"


def test_settings_jadwal_mode_eksplisit_dihormati(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"frekuensi": "harian", "jam": "01:00", "mode": "manual"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "manual"
    assert body["cron"] == "0 1 * * *"


@pytest.mark.parametrize(
    "payload",
    [
        {"setiap": 6},
        {"jam": "01:00"},
        {"frekuensi": "harian"},
        {"frekuensi": "mingguan", "jam": "09:00"},
        {"frekuensi": "jam", "setiap": 0},
        {"frekuensi": "kustom"},
        {"frekuensi": "tahunan"},
    ],
)
def test_settings_jadwal_tidak_valid_ditolak(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, object],
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings", json=payload, headers=_auth(token)
    )
    assert response.status_code == 422, response.text


def test_settings_update_unknown_wilayah_rejected(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"filter_wilayah": "kalimantan"},
        headers=_auth(token),
    )
    assert response.status_code == 422


def test_settings_update_wilayah_detail_disimpan_kanonik(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")

    response = client.put(
        "/api/admin/scrape/settings",
        json={"filter_wilayah": "Jabar"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["filter_wilayah"] == "jawa barat"

    response = client.put(
        "/api/admin/scrape/settings",
        json={"filter_wilayah": "Kota Bandung"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["filter_wilayah"] == "kota bandung"


def test_settings_update_kabupaten_tidak_ada_di_jawa_ditolak(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"filter_wilayah": "kabupaten banjar"},
        headers=_auth(token),
    )
    assert response.status_code == 422


def test_settings_update_rentang_tanggal(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")

    response = client.put(
        "/api/admin/scrape/settings",
        json={"tanggal_awal": "2026-11-10", "tanggal_akhir": "2026-12-25"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tanggal_awal"] == "2026-11-10"
    assert body["tanggal_akhir"] == "2026-12-25"

    # GET juga menampilkan nilai yang tersimpan.
    response = client.get(
        "/api/admin/scrape/settings", headers=_auth(token)
    )
    assert response.status_code == 200
    assert response.json()["tanggal_awal"] == "2026-11-10"
    assert response.json()["tanggal_akhir"] == "2026-12-25"


def test_settings_rentang_tanggal_terbalik_ditolak(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.put(
        "/api/admin/scrape/settings",
        json={"tanggal_awal": "2026-12-25", "tanggal_akhir": "2026-11-10"},
        headers=_auth(token),
    )
    assert response.status_code == 422


def test_settings_hapus_rentang_tanggal_dengan_null(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    client.put(
        "/api/admin/scrape/settings",
        json={"tanggal_awal": "2026-11-10", "tanggal_akhir": "2026-12-25"},
        headers=_auth(token),
    )

    response = client.put(
        "/api/admin/scrape/settings",
        json={"tanggal_awal": None, "tanggal_akhir": None},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["tanggal_awal"] is None
    assert response.json()["tanggal_akhir"] is None


def test_trigger_scrape_meneruskan_rentang_tanggal(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, object] = {}

    class FakeService:
        def __init__(self, db, **kwargs) -> None:  # noqa: ANN001
            captured.update(kwargs)
            self.db = db

        def scrape(self, **kwargs):  # noqa: ANN003, ANN201
            run = ScrapeRun(
                started_at=datetime.now(),
                tahun=str(kwargs["tahun"]),
                jenis_paket="tender",
                status="success",
            )
            self.db.add(run)
            self.db.commit()
            self.db.refresh(run)
            return run

    monkeypatch.setattr("app.api.routes.admin.ScraperService", FakeService)
    token = _token(client, "superadmin", "Superadmin#123")

    response = client.post(
        "/api/admin/scrape"
        "?tanggal_awal=2026-11-10&tanggal_akhir=2026-12-25",
        headers=_auth(token),
    )

    assert response.status_code == 200, response.text
    assert captured["tanggal_awal"] == date(2026, 11, 10)
    assert captured["tanggal_akhir"] == date(2026, 12, 25)


def test_trigger_scrape_tanggal_butuh_detail(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    response = client.post(
        "/api/admin/scrape"
        "?tanggal_awal=2026-11-10&tanggal_akhir=2026-12-25&detail=false",
        headers=_auth(token),
    )
    assert response.status_code == 422


def test_settings_revert_to_manual(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.reload_schedule", lambda: None)
    token = _token(client, "superadmin", "Superadmin#123")
    client.put(
        "/api/admin/scrape/settings",
        json={"mode": "auto", "cron": "0 */6 * * *"},
        headers=_auth(token),
    )
    response = client.put(
        "/api/admin/scrape/settings",
        json={"mode": "manual"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["mode"] == "manual"
