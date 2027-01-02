import asyncio
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from lecture_core.accounts import passwords, service
from lecture_core.accounts.attempts import network_of
from lecture_core.accounts.models import LoginAttempt, LoginSession, User
from lecture_core.app import create_app
from lecture_core.config import Settings
from lecture_core.errors import ApiError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import PASSWORD, NewClient, NewUser

pytestmark = pytest.mark.anyio


async def log_in(
    client: httpx2.AsyncClient, password: str = PASSWORD, email: str = "co.lan@example.com"
) -> httpx2.Response:
    return await client.post("auth/login", json={"email": email, "password": password})


async def count(db: AsyncSession, table: type[LoginAttempt] | type[LoginSession]) -> int:
    return await db.scalar(select(func.count()).select_from(table)) or 0


async def test_dang_nhap_roi_dang_xuat(client: httpx2.AsyncClient, new_user: NewUser) -> None:
    await new_user()
    assert (await client.get("me")).json()["code"] == "login_required"
    response = await log_in(client, email="  Co.Lan@Example.com ")
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    me = (await client.get("me")).json()
    assert me == response.json()
    assert (me["email"], me["role"], me["credit_balance"]) == ("co.lan@example.com", "teacher", 0)
    assert not any("password" in key for key in me)

    old = client.cookies["session"]
    assert (await client.post("auth/logout")).status_code == 204
    assert "session" not in client.cookies
    client.cookies.set("session", old)
    assert (await client.get("me")).status_code == 401


async def test_cookie_tren_https(settings: Settings, new_user: NewUser) -> None:
    await new_user()
    origin = "https://example.com"
    app = create_app(settings.model_copy(update={"web_origin": origin}))
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app),
        base_url=f"{origin}/api/v1/",
        headers={"origin": origin},
    ) as client:
        cookie = (await log_in(client)).headers["set-cookie"]
        assert cookie.startswith("__Host-session=")
        assert "Secure" in cookie
        assert "Path=/" in cookie
        assert (await client.get("me")).status_code == 200


async def test_sai_mat_khau_va_email_la_tra_loi_nhu_nhau(
    client: httpx2.AsyncClient, new_user: NewUser
) -> None:
    await new_user()
    wrong = await log_in(client, "mat-khau-sai")
    unknown = await log_in(client, email="khong.co@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["code"] == "wrong_credentials"


async def test_phien_het_han(
    client: httpx2.AsyncClient, new_user: NewUser, db: AsyncSession
) -> None:
    await new_user()
    await log_in(client)
    await db.execute(update(LoginSession).values(expires_at=datetime.now(UTC)))
    await db.commit()
    assert (await client.get("me")).status_code == 401


async def test_doi_mat_khau_lam_mat_moi_phien(new_client: NewClient, new_user: NewUser) -> None:
    await new_user()
    here, there = new_client(), new_client()
    await log_in(here)
    await log_in(there)
    wrong = await here.put("me/password", json={"current": "sai", "new": "mat-khau-moi"})
    assert (wrong.status_code, wrong.json()["code"]) == (422, "wrong_password")
    assert (await there.get("me")).status_code == 200

    done = await here.put("me/password", json={"current": PASSWORD, "new": "mat-khau-moi"})
    assert done.status_code == 204
    assert (await here.get("me")).status_code == 401
    assert (await there.get("me")).status_code == 401
    assert (await log_in(here)).status_code == 401
    assert (await log_in(here, "mat-khau-moi")).status_code == 200


async def test_mat_khau_ngan_bi_tu_choi_va_khong_bi_gui_tra_lai(
    client: httpx2.AsyncClient, new_user: NewUser
) -> None:
    await new_user()
    await log_in(client)
    response = await client.put("me/password", json={"current": PASSWORD, "new": "ngan"})
    assert response.status_code == 422
    assert response.json()["details"]["fields"][0]["at"] == ["body", "new"]
    assert PASSWORD not in response.text
    assert "ngan" not in response.text


async def test_khoa_tai_khoan(
    client: httpx2.AsyncClient, new_user: NewUser, db: AsyncSession
) -> None:
    user = await new_user()
    await log_in(client)
    await service.set_locked(db, user, True)
    assert (await client.get("me")).status_code == 401
    assert (await log_in(client, "mat-khau-sai")).json()["code"] == "wrong_credentials"
    response = await log_in(client)
    assert (response.status_code, response.json()["code"]) == (403, "account_locked")
    await service.set_locked(db, user, False)
    assert (await log_in(client)).status_code == 200


async def test_sai_10_lan_thi_khoa_tai_khoan_do_15_phut(
    new_client: NewClient, new_user: NewUser, db: AsyncSession
) -> None:
    await new_user()
    await new_user("thay.nam@example.com")
    # Gửi cùng lúc, mỗi yêu cầu từ một mạng, vẫn chỉ được đúng 10 lần thử.
    tries = await asyncio.gather(
        *(log_in(new_client(f"10.0.1.{i}"), "mat-khau-sai") for i in range(15))
    )
    assert sorted(r.status_code for r in tries) == [401] * 10 + [429] * 5

    # Mật khẩu đúng cũng phải đợi; tài khoản khác thì không bị ảnh hưởng.
    client = new_client()
    blocked = await log_in(client)
    assert (blocked.status_code, blocked.json()["code"]) == (429, "too_many_requests")
    assert 14 * 60 < int(blocked.headers["retry-after"]) <= 15 * 60
    assert (await log_in(client, email="thay.nam@example.com")).status_code == 200

    # Hết 15 phút thì vào được.
    await db.execute(
        update(LoginAttempt).values(created_at=LoginAttempt.created_at - timedelta(minutes=15))
    )
    await db.commit()
    assert (await log_in(client)).status_code == 200
    assert await count(db, LoginAttempt) == 0


async def test_sai_50_lan_tu_mot_mang(
    new_client: NewClient, new_user: NewUser, db: AsyncSession
) -> None:
    await new_user()
    db.add_all(LoginAttempt(email=f"{i}@example.com", network="10.0.0.1") for i in range(49))
    await db.commit()
    here = new_client("10.0.0.1")
    # Đăng nhập đúng không bị tính vào số lần sai của mạng.
    for _ in range(3):
        assert (await log_in(here)).status_code == 200
    assert (await log_in(here, "mat-khau-sai")).status_code == 401
    blocked = await log_in(here)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    assert (await log_in(new_client("10.0.0.2"))).status_code == 200


async def test_do_mat_khau_hien_tai_cung_bi_gioi_han(
    client: httpx2.AsyncClient, new_user: NewUser
) -> None:
    await new_user()
    await log_in(client)
    body = {"current": "mat-khau-sai", "new": "mat-khau-moi"}
    for _ in range(10):
        assert (await client.put("me/password", json=body)).status_code == 422
    assert (await client.put("me/password", json=body)).status_code == 429


async def test_doi_mat_khau_dung_luc_dang_nhap_bang_mat_khau_cu(
    client: httpx2.AsyncClient,
    new_user: NewUser,
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await new_user()
    real = passwords.verify_password

    async def slow(password: str, password_hash: str | None) -> bool:
        ok = await real(password, password_hash)
        await service.set_password(db, user, "mat-khau-moi")
        return ok

    monkeypatch.setattr(service, "verify_password", slow)
    assert (await log_in(client)).status_code == 401
    assert await count(db, LoginSession) == 0


async def test_email_la(client: httpx2.AsyncClient, new_user: NewUser) -> None:
    assert (await log_in(client, email="a\x00b")).status_code == 422
    await new_user()
    with pytest.raises(ApiError, match="in_use"):
        await new_user("CO.LAN@example.com")


@pytest.mark.parametrize(
    ("host", "network"),
    [
        ("1.2.3.4", "1.2.3.4"),
        ("::ffff:1.2.3.4", "1.2.3.4"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        (None, "unknown"),
    ],
)
def test_dia_chi_mang(host: str | None, network: str) -> None:
    assert network_of(host) == network


async def test_khong_luu_ma_phien_hay_mat_khau_goc(
    client: httpx2.AsyncClient, new_user: NewUser, db: AsyncSession
) -> None:
    await new_user()
    await log_in(client)
    session = (await db.scalars(select(LoginSession))).one()
    assert client.cookies["session"].encode() not in session.token_hash
    user = (await db.scalars(select(User))).one()
    assert user.password_hash.startswith("$argon2id$")
