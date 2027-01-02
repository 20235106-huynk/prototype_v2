"""Kho file, tải lên, chỗ đang dùng và bộ dọn (spec/core/05, mục 3)."""

import asyncio
import io
import struct
import zipfile
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import boto3
import httpx2
import pytest
from fastapi import FastAPI
from lecture_core.accounts.models import User
from lecture_core.body_limit import JSON_LIMIT
from lecture_core.config import Settings
from lecture_core.errors import ApiError
from lecture_core.files import kinds, service, upload
from lecture_core.files.models import File, FileRef
from lecture_core.files.storage import LocalStorage, S3Storage, Storage, StorageError
from moto.server import ThreadedMotoServer
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import ORIGIN, PASSWORD, NewClient, NewUser

pytestmark = pytest.mark.anyio

PNG = b"\x89PNG\r\n\x1a\n" + bytes(64)


def office(name: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(name, "<x/>")
    return data.getvalue()


@pytest.mark.parametrize(
    ("data", "kind"),
    [
        (PNG, kinds.PNG),
        (b"\xff\xd8\xff\xe0", kinds.JPEG),
        (b"RIFF\0\0\0\0WEBPVP8 ", kinds.WEBP),
        (b"RIFF\0\0\0\0WAVEfmt ", kinds.WAV),
        (b"ID3\x04", kinds.MP3),
        (b"\xff\xfb\x90\x00", kinds.MP3),
        (b"\0\0\0\x20ftypM4A ", kinds.M4A),
        (b"%PDF-1.7", kinds.PDF),
        (b"rac\n%PDF-1.4", kinds.PDF),
        (office("word/document.xml"), kinds.DOCX),
        (office("ppt/presentation.xml"), kinds.PPTX),
        ("Bài 1. Xin chào".encode(), kinds.TEXT),
        (b"\xef\xbb\xbfabc", kinds.TEXT),
        # Chữ bị cắt giữa một ký tự ở chỗ nối hai lần đọc vẫn phải đọc được.
        (b"a" + "ế".encode() * 30_000, kinds.TEXT),
        (b"", None),
        (b"\xff\xf1\x50\x80", None),  # AAC
        (b"\0\0\0\x20ftypheic", None),
        (office("xl/workbook.xml"), None),
        (b"PK\x03\x04hong", None),
        (b"MZ\x90\x00", None),
        ("Xin chào".encode("utf-16"), None),
        (b"abc\xe1\xba", None),
    ],
)
def test_nhan_loai_theo_noi_dung(tmp_path: Path, data: bytes, kind: str | None) -> None:
    path = tmp_path / "x"
    path.write_bytes(data)
    assert kinds.detect(path) == kind


@pytest.fixture(scope="module")
def s3() -> Iterator[Settings]:
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    host, port = server.get_host_and_port()
    found = Settings.model_validate(
        {
            "s3_endpoint": f"http://{host}:{port}",
            "s3_bucket": "kho",
            "s3_access_key": "a",
            "s3_secret_key": "b",
            "s3_region": "us-east-1",
        }
    )
    boto3.client(
        "s3",
        endpoint_url=found.s3_endpoint,
        aws_access_key_id="a",
        aws_secret_access_key="b",
        region_name="us-east-1",
    ).create_bucket(Bucket="kho")
    yield found
    server.stop()


@pytest.fixture(params=["local", "s3"])
def storage(request: pytest.FixtureRequest, tmp_path: Path) -> Storage:
    if request.param == "s3":
        return S3Storage(request.getfixturevalue("s3"))
    return LocalStorage(tmp_path / "kho", 60, "/api/v1")


async def test_hai_loai_kho_chay_nhu_nhau(storage: Storage, tmp_path: Path) -> None:
    source, target = tmp_path / "a", tmp_path / "b"
    source.write_bytes(PNG)
    await storage.check()
    await storage.save("u/1", source, kinds.PNG)
    await storage.load("u/1", target)
    assert target.read_bytes() == PNG
    await storage.delete("u/1")
    await storage.delete("u/1")
    with pytest.raises(StorageError):
        await storage.load("u/1", target)


async def test_duong_dan_s3_mo_duoc_va_co_han(s3: Settings, tmp_path: Path) -> None:
    source = tmp_path / "a"
    source.write_bytes(PNG)
    storage = S3Storage(s3)
    await storage.save("u/2", source, kinds.PNG)
    url = storage.url("u/2", kinds.PNG)
    assert parse_qs(urlsplit(url).query)["X-Amz-Expires"] == [str(s3.file_url_seconds)]
    async with httpx2.AsyncClient() as web:
        response = await web.get(url)
    assert (response.content, response.headers["content-type"]) == (PNG, kinds.PNG)


async def test_kho_s3_hong_thi_bao_loi_cua_kho(s3: Settings, tmp_path: Path) -> None:
    source = tmp_path / "a"
    source.write_bytes(PNG)
    storage = S3Storage(s3.model_copy(update={"s3_bucket": "khong-co"}))
    with pytest.raises(StorageError):
        await storage.save("u/1", source, kinds.PNG)
    with pytest.raises(StorageError):
        await storage.check()


async def test_khoa_khong_ra_khoi_thu_muc(tmp_path: Path) -> None:
    storage = LocalStorage(tmp_path / "kho", 60, "")
    for key in ("../x", "/etc/passwd", ".secret"):
        with pytest.raises(StorageError):
            await storage.load(key, tmp_path / "ra")


@pytest.fixture
async def user(client: httpx2.AsyncClient, new_user: NewUser) -> User:
    user = await new_user()
    await client.post("auth/login", json={"email": user.email, "password": PASSWORD})
    return user


async def send(client: httpx2.AsyncClient, data: bytes) -> httpx2.Response:
    return await client.post("files", files={"file": ("../la.exe", data, "text/html")})


async def test_tai_len_roi_mo(
    client: httpx2.AsyncClient, new_client: NewClient, new_user: NewUser, user: User
) -> None:
    response = await send(client, PNG)
    assert response.status_code == 201
    file = response.json()
    assert file.keys() == {"id", "media_type", "size", "url"}
    assert (file["media_type"], file["size"]) == (kinds.PNG, len(PNG))
    opened = await client.get(ORIGIN + file["url"])
    assert (opened.content, opened.headers["content-type"]) == (PNG, kinds.PNG)
    assert opened.headers["x-content-type-options"] == "nosniff"
    part = await client.get(ORIGIN + file["url"], headers={"range": "bytes=0-3"})
    assert (part.status_code, part.content) == (206, PNG[:4])
    assert (await client.get(f"files/{file['id']}")).json()["size"] == len(PNG)

    other = new_client()
    assert (await other.get(f"files/{file['id']}")).status_code == 401
    assert (await send(other, PNG)).status_code == 401
    await new_user("khac@example.com")
    await other.post("auth/login", json={"email": "khac@example.com", "password": PASSWORD})
    assert (await other.get(f"files/{file['id']}")).status_code == 404


async def test_ve_sai_hoac_het_han(app: FastAPI, client: httpx2.AsyncClient, user: User) -> None:
    url = ORIGIN + (await send(client, PNG)).json()["url"]
    assert (await client.get(url)).status_code == 200
    for wrong in (url[:-1] + ("0" if url[-1] != "0" else "1"), "files/local/x", "files/local/é.é"):
        assert (await client.get(wrong)).status_code == 404
    app.state.storage._url_seconds = -1
    url = ORIGIN + (await send(client, PNG)).json()["url"]
    assert (await client.get(url)).status_code == 404


async def test_file_khong_hop_le(client: httpx2.AsyncClient, user: User, db: AsyncSession) -> None:
    for data in (b"", b"%PDF-1.7", b"MZ"):
        response = await send(client, data)
        assert (response.status_code, response.json()["code"]) == (422, "unreadable_file")
    response = await client.post("files", files={"khac": PNG})
    assert (response.status_code, response.json()["code"]) == (422, "invalid_input")
    assert await db.scalar(select(func.count()).select_from(File)) == 0


async def test_file_qua_lon(client: httpx2.AsyncClient, user: User) -> None:
    assert (await send(client, PNG + bytes(upload.MAX_BYTES - len(PNG)))).status_code == 201

    async def no_length() -> AsyncIterator[bytes]:
        for _ in range(30):
            yield bytes(1 << 20)

    form = {"content-type": "multipart/form-data; boundary=x"}
    too_big = [
        await send(client, PNG + bytes(upload.MAX_BYTES)),
        await send(client, PNG + bytes(upload.MAX_BYTES + (2 << 20))),
        await client.post("files", content=no_length(), headers=form),
        await client.post("auth/login", content=no_length()),
        await client.post("auth/login", content=bytes(JSON_LIMIT + 1)),
    ]
    for response in too_big:
        assert (response.status_code, response.json()["code"]) == (413, "file_too_large")


async def test_kho_hong(
    app: FastAPI, client: httpx2.AsyncClient, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_: object) -> None:
        raise StorageError

    monkeypatch.setattr(app.state.storage, "save", broken)
    monkeypatch.setattr(app.state.storage, "check", broken)
    for response in (await send(client, PNG), await client.get("health")):
        assert (response.status_code, response.json()["code"]) == (503, "service_off")
        assert response.json()["details"] == {"service": "storage"}


async def add(app: FastAPI, db: AsyncSession, user: User, tmp_path: Path) -> UUID:
    source = tmp_path / "nguon"
    source.write_bytes(PNG + struct.pack("d", 1))
    return (await service.add_file(db, app.state.storage, user.id, source, kinds.PNG)).id


async def use(db: AsyncSession, user: User, lesson: UUID, *files: UUID) -> None:
    await service.set_refs(db, user.id, "lesson", lesson, files)
    await db.commit()


async def age(db: AsyncSession, days: int) -> None:
    await db.execute(
        text("UPDATE files SET unused_since = unused_since - make_interval(days => :d)"),
        {"d": days},
    )
    await db.commit()


async def unused(db: AsyncSession) -> set[UUID]:
    return set(await db.scalars(select(File.id).where(File.unused_since.is_not(None))))


async def test_ghi_cho_dang_dung(
    app: FastAPI, db: AsyncSession, new_user: NewUser, tmp_path: Path
) -> None:
    user = await new_user()
    a, b = [await add(app, db, user, tmp_path) for _ in range(2)]
    one, two = uuid4(), uuid4()
    assert await unused(db) == {a, b}
    await use(db, user, one, a, b, a)
    await use(db, user, two, a)
    assert await unused(db) == set()
    await use(db, user, one)
    assert await unused(db) == {b}  # `a` còn bài thứ hai dùng
    await use(db, user, one, b)
    assert await unused(db) == set()
    assert await db.scalar(select(func.count()).select_from(FileRef)) == 2


async def test_khong_dung_duoc_file_cua_nguoi_khac(
    app: FastAPI, db: AsyncSession, new_user: NewUser, tmp_path: Path
) -> None:
    owner, other = await new_user(), await new_user("khac@example.com")
    file = await add(app, db, owner, tmp_path)
    for wanted in (file, uuid4()):
        with pytest.raises(ApiError) as error:
            await service.set_refs(db, other.id, "lesson", uuid4(), [wanted])
        assert error.value.details == {"files": [str(wanted)]}


async def test_don_file_khong_ai_dung(
    app: FastAPI, db: AsyncSession, new_user: NewUser, tmp_path: Path
) -> None:
    user = await new_user()
    used, old = [await add(app, db, user, tmp_path) for _ in range(2)]
    await use(db, user, uuid4(), used)
    key = await db.scalar(select(File.key).where(File.id == old))
    path = app.state.storage._path(key)

    await age(db, 6)
    assert await service.sweep(app.state.sessions, app.state.storage) == 0
    assert path.exists()
    await age(db, 2)
    assert await service.sweep(app.state.sessions, app.state.storage) == 1
    assert not path.exists()
    assert list(await db.scalars(select(File.id))) == [used]


async def test_bo_don_gap_dung_luc_luu_bai(
    app: FastAPI, db: AsyncSession, new_user: NewUser, tmp_path: Path
) -> None:
    user = await new_user()
    file = await add(app, db, user, tmp_path)
    await age(db, 8)
    # Bài đang lưu, chưa commit: bộ dọn bỏ qua chứ không chờ và không xóa.
    await service.set_refs(db, user.id, "lesson", uuid4(), [file])
    async with asyncio.timeout(5):
        assert await service.sweep(app.state.sessions, app.state.storage) == 0
    await db.commit()
    assert await service.sweep(app.state.sessions, app.state.storage) == 0
    assert list(await db.scalars(select(File.id))) == [file]


async def test_hai_bai_cung_bo_mot_file(
    app: FastAPI, db: AsyncSession, new_user: NewUser, tmp_path: Path
) -> None:
    user = await new_user()
    files = [await add(app, db, user, tmp_path) for _ in range(4)]
    lessons = [uuid4(), uuid4()]
    for lesson in lessons:
        await use(db, user, lesson, *files)

    async def drop(lesson: UUID) -> None:
        async with app.state.sessions() as own:
            await use(own, user, lesson)

    async with asyncio.timeout(10):
        await asyncio.gather(*(drop(lesson) for lesson in lessons))
    assert await unused(db) == set(files)
