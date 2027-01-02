import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from lecture_core.app import create_app
from lecture_core.config import Settings, load_settings

from tests.conftest import NewClient

pytestmark = pytest.mark.anyio


async def test_health(client: httpx2.AsyncClient) -> None:
    response = await client.get("health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_health_khi_mat_co_so_du_lieu() -> None:
    app = create_app(Settings(database_url="postgresql+psycopg://x:x@127.0.0.1:1/x"))
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url="http://x") as web:
        response = await web.get("/api/v1/health")
    assert (response.status_code, response.json()["code"]) == (503, "service_off")


async def test_loi_cung_mot_mau(app: FastAPI, client: httpx2.AsyncClient) -> None:
    @app.get("/api/v1/hong")
    def crash() -> None:
        raise RuntimeError("chi tiết nội bộ")

    for path, status, code in [
        ("khong-co", 404, "not_found"),
        ("auth/login", 405, "bad_request"),
        ("hong", 500, "internal_error"),
    ]:
        response = await client.get(path)
        assert response.status_code == status
        assert response.json().keys() == {"code", "message", "details"}
        assert response.json()["code"] == code
        assert "nội bộ" not in response.text


@pytest.mark.parametrize("origin", [None, "null", "https://trang-khac.example"])
async def test_lenh_ghi_phai_tu_trang_cua_he_thong(
    new_client: NewClient, origin: str | None
) -> None:
    client = new_client(origin=origin)
    response = await client.post("auth/logout")
    assert (response.status_code, response.json()["code"]) == (403, "bad_origin")
    assert (await client.get("health")).status_code == 200


def test_bang_trong_code_khop_migration(settings: Settings) -> None:
    config = Config()
    config.set_main_option("script_location", "lecture_core:migrations")
    command.check(config)


def test_cau_hinh_that_phai_dat_du(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LECTURE_ENVIRONMENT", "prod")
    monkeypatch.delenv("LECTURE_DATABASE_URL", raising=False)
    monkeypatch.delenv("LECTURE_WEB_ORIGIN", raising=False)
    with pytest.raises(SystemExit) as missing:
        load_settings()
    for name in ("WEB_ORIGIN", "WEB_PACKAGES_FILE", "S3_BUCKET", "S3_SECRET_KEY", "AI_KEY"):
        assert f"LECTURE_{name}" in str(missing.value)
    monkeypatch.setenv("LECTURE_DATABASE_URL", "postgresql://bi-mat")
    monkeypatch.setenv("LECTURE_WEB_ORIGIN", "http://example.com")
    monkeypatch.setenv("LECTURE_WEB_PACKAGES_FILE", "packages.json")
    for name in ("S3_ENDPOINT", "S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY", "AI_KEY"):
        monkeypatch.setenv(f"LECTURE_{name}", "bi-mat")
    with pytest.raises(SystemExit) as error:
        load_settings()
    assert "https://" in str(error.value)
    assert "bi-mat" not in str(error.value)


def test_kho_s3_phai_khai_du_bon_bien(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LECTURE_S3_BUCKET", "kho")
    with pytest.raises(SystemExit, match="S3_ENDPOINT, LECTURE_S3_ACCESS_KEY"):
        load_settings()


def test_doi_mot_gia_khong_mat_cac_gia_khac(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LECTURE_PRICES", '{"slides": {"cost": 8}}')
    monkeypatch.setenv("LECTURE_WORKER_SLOTS", '{"video": 2}')
    settings = load_settings()
    assert (settings.prices["slides"].cost, settings.prices["outline"].free_per_day) == (8, 15)
    assert settings.worker_slots == {"compose": 3, "read": 3, "video": 2}
