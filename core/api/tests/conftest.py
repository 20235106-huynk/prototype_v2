"""Test chạy với PostgreSQL thật: `docker compose -f compose.dev.yaml up -d --wait`."""

import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path

import httpx2
import psycopg
import pytest
from fastapi import FastAPI
from lecture_core.accounts import service
from lecture_core.accounts.models import Role, User
from lecture_core.app import create_app
from lecture_core.cli import migrate
from lecture_core.config import Settings
from lecture_core.db import Base
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from tests import fake

ORIGIN = "http://localhost:3010"
PASSWORD = "mat-khau-dung"
# Chỉ lấy máy chủ từ biến môi trường. Tên cơ sở dữ liệu luôn bắt đầu bằng lecture_test, vì test
# xóa sạch mọi bảng. Đặt TEST_PART khác nhau để chạy nhiều nhóm test cùng lúc.
TEST_DB = "lecture_test" + re.sub(r"\W", "", os.environ.get("TEST_PART", ""))
URL = make_url(os.environ.get("LECTURE_DATABASE_URL") or Settings().database_url).set(
    database=TEST_DB
)


def connect(database: str) -> psycopg.Connection:
    dsn = URL.set(drivername="postgresql", database=database)
    return psycopg.connect(
        dsn.render_as_string(hide_password=False), autocommit=True, connect_timeout=5
    )


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


def recreate_db() -> None:
    """Xóa rồi tạo lại cơ sở dữ liệu test, và trỏ cấu hình vào đó."""
    with connect("postgres") as db:
        db.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        db.execute(f"CREATE DATABASE {TEST_DB}")
        # Không đợi ghi xuống đĩa cho nhanh; khóa và giao dịch vẫn như thật.
        db.execute(f"ALTER DATABASE {TEST_DB} SET synchronous_commit = off")
    os.environ["LECTURE_DATABASE_URL"] = URL.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def settings() -> Iterator[Settings]:
    recreate_db()
    # Test không bao giờ được gọi model thật hay thuê máy thật.
    for key in ("LECTURE_AI_KEY", "LECTURE_VAST_KEY"):
        os.environ.pop(key, None)
    migrate()
    yield Settings()


@pytest.fixture
def clean_db(settings: Settings, tmp_path: Path) -> Settings:
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with connect(TEST_DB) as db:
        db.execute(f"TRUNCATE {tables}".encode())
    return settings.model_copy(update={"local_files": tmp_path / "files"})


@pytest.fixture
async def app(clean_db: Settings) -> AsyncIterator[FastAPI]:
    app = create_app(clean_db, fake.KINDS)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def db(app: FastAPI) -> AsyncIterator[AsyncSession]:
    async with app.state.sessions() as db:
        yield db


type NewClient = Callable[..., httpx2.AsyncClient]


@pytest.fixture
async def new_client(app: FastAPI) -> AsyncIterator[NewClient]:
    """Mỗi lần gọi là một trình duyệt mới, có cookie riêng."""
    clients = []

    def make(host: str = "10.0.0.1", origin: str | None = ORIGIN) -> httpx2.AsyncClient:
        client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app, raise_app_exceptions=False, client=(host, 1)),
            base_url=f"{ORIGIN}/api/v1/",
            headers={"origin": origin} if origin else {},
        )
        clients.append(client)
        return client

    yield make
    for client in clients:
        await client.aclose()


@pytest.fixture
def client(new_client: NewClient) -> httpx2.AsyncClient:
    return new_client()


type NewUser = Callable[..., Awaitable[User]]


@pytest.fixture
def new_user(db: AsyncSession) -> NewUser:
    async def make(email: str = "co.lan@example.com", role: Role = Role.TEACHER) -> User:
        return await service.create_user(db, email, "Cô Lan", PASSWORD, role)

    return make
