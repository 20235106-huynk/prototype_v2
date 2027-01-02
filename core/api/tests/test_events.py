"""Kênh tiến độ, chạy trên máy chủ HTTP thật vì bản giả của httpx2 đợi hết câu trả lời."""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import httpx2
import pytest
import uvicorn
from fastapi import FastAPI
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.lessons.models import Lesson
from lecture_core.runs import routes, service
from lecture_core.runs.kinds import RunResult
from lecture_core.runs.models import Run
from sqlalchemy import text

from tests import fake
from tests.conftest import PASSWORD, NewUser

pytestmark = pytest.mark.anyio

type Event = tuple[str, Any]


class Browser:
    def __init__(self, client: httpx2.AsyncClient, app: FastAPI, lesson: Lesson) -> None:
        self.client = client
        self.app = app
        self.lesson = lesson
        self.path = f"lessons/{lesson.id}"

    async def open_run(self) -> Run:
        async with self.app.state.sessions.begin() as db:
            kind, user, lesson = fake.KINDS["write"], self.lesson.user_id, self.lesson.id
            return await service.open_run(db, user, lesson, kind, fake.Input(), 10, uuid4())

    async def claim(self) -> Run:
        async with self.app.state.sessions.begin() as db:
            run = await service.claim(db, ["write"])
        assert run
        return run

    @asynccontextmanager
    async def events(self) -> AsyncIterator[Callable[[], Awaitable[Event]]]:
        async with self.client.stream("GET", f"{self.path}/events") as response:
            assert response.headers["content-type"].startswith("text/event-stream")
            lines = response.aiter_lines()

            async def following() -> Event:
                name = ""
                async with asyncio.timeout(5):
                    async for line in lines:
                        if line.startswith("event: "):
                            name = line.removeprefix("event: ")
                        elif line.startswith("data: "):
                            return name, json.loads(line.removeprefix("data: "))
                return "closed", None

            yield following


@pytest.fixture
async def browser(app: FastAPI, new_user: NewUser) -> AsyncIterator[Browser]:
    user = await new_user()
    async with app.state.sessions.begin() as db:
        await change_balance(db, user.id, EntryKind.GRANT, 50, reason="thử")
        lesson = Lesson(user_id=user.id, title="Bài thử")
        db.add(lesson)
    config = uvicorn.Config(app, port=0, lifespan="off", log_level="warning")
    server = uvicorn.Server(config)
    serving = asyncio.create_task(server.serve())
    async with asyncio.timeout(5):
        while not (server.started and app.state.run_channel.listening):
            await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    origin = {"origin": app.state.settings.web_origin}
    async with httpx2.AsyncClient(
        base_url=f"http://127.0.0.1:{port}/api/v1/", headers=origin
    ) as client:
        await client.post("auth/login", json={"email": user.email, "password": PASSWORD})
        yield Browser(client, app, lesson)
    server.should_exit = True
    await serving


async def test_thay_du_moi_buoc(browser: Browser) -> None:
    sessions = browser.app.state.sessions
    async with browser.events() as following:
        assert await following() == ("snapshot", {"runs": [], "content_version": 0})
        opened = await browser.open_run()
        name, data = await following()
        assert (name, data["id"], data["status"]) == ("run", str(opened.id), "queued")
        run = await browser.claim()
        assert (await following())[1]["status"] == "running"
        async with sessions.begin() as db:
            await service.set_progress(db, run.id, run.lease, 40, "Đang soạn phần 2")
        _, data = await following()
        assert (data["progress"], data["message"]) == (40, "Đang soạn phần 2")

        # Tải lại trang giữa chừng vẫn thấy tiến độ.
        async with browser.events() as again:
            name, data = await again()
            assert (name, data["runs"][0]["progress"]) == ("snapshot", 40)

        result = RunResult(data={"slide": "a", "fail": ""}, refund=3)
        async with sessions.begin() as db:
            await service.finish(db, fake.KINDS["write"], run.id, run.lease, result)
        _, data = await following()
        assert (data["status"], data["refunded"]) == ("completed", 3)
        assert await following() == ("lesson", {"content_version": 1})


async def test_chi_nhan_tin_cua_bai_minh(browser: Browser) -> None:
    async with browser.app.state.sessions.begin() as db:
        other = Lesson(user_id=browser.lesson.user_id, title="Bài khác")
        db.add(other)
    async with browser.events() as following:
        await following()
        await Browser(browser.client, browser.app, other).open_run()
        mine = await browser.open_run()
        assert (await following())[1]["id"] == str(mine.id)


async def test_dung_thi_bao_so_credit_duoc_hoan(browser: Browser) -> None:
    run = await browser.open_run()
    async with browser.events() as following:
        await following()
        answer = (await browser.client.post(f"runs/{run.id}/cancel")).json()
        _, data = await following()
        assert answer["refunded"] == data["refunded"] == 10
        assert data["status"] == "cancelled"


async def test_mat_ket_noi_nghe_thi_dong_kenh_roi_mo_lai_duoc(browser: Browser) -> None:
    run = await browser.open_run()
    async with browser.events() as following:
        await following()
        async with browser.app.state.sessions() as db:
            await db.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND query = 'LISTEN run_changed'"
                )
            )
        assert await following() == ("closed", None)
    refused = await browser.client.get(f"{browser.path}/events")
    assert (refused.status_code, refused.json()["code"]) == (503, "service_off")
    # Lúc này web hỏi đường dẫn thường.
    found = (await browser.client.get(f"{browser.path}/runs")).json()
    assert found["runs"][0]["id"] == str(run.id)
    async with asyncio.timeout(5):
        while not browser.app.state.run_channel.listening:
            await asyncio.sleep(0.05)
    async with browser.events() as following:
        assert (await following())[0] == "snapshot"


async def test_kenh_khong_giu_ket_noi_co_so_du_lieu(
    browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    pool = browser.app.state.sessions.kw["bind"].pool
    async with browser.events() as following:
        await following()
        await asyncio.sleep(0.05)
        assert pool.checkedout() == 0
    monkeypatch.setattr(routes, "CHANNEL_SECONDS", 0.05)
    async with browser.events() as following:
        await following()
        assert await following() == ("closed", None)
    async with asyncio.timeout(5):
        while browser.app.state.run_channel._watchers:
            await asyncio.sleep(0.01)


async def test_bai_cua_nguoi_khac(browser: Browser, new_user: NewUser) -> None:
    other = await new_user("khac@example.com")
    await browser.client.post("auth/login", json={"email": other.email, "password": PASSWORD})
    for path in ("", "/events", "/runs", "/costs"):
        assert (await browser.client.get(browser.path + path)).status_code == 404
    await browser.client.post("auth/logout")
    assert (await browser.client.get(f"{browser.path}/events")).status_code == 401


async def test_khung_bai_va_gia(browser: Browser) -> None:
    lesson = (await browser.client.get(browser.path)).json()
    assert (lesson["title"], lesson["has_slides"]) == ("Bài thử", False)
    listed = (await browser.client.get(f"{browser.path}/costs")).json()
    costs = {item["kind"]: item for item in listed}
    write = {"kind": "write", "cost": 10, "free_left": 0, "unavailable": None}
    assert costs["write"] == write
    assert costs["free"] == {"kind": "free", "cost": 1, "free_left": 1, "unavailable": None}
