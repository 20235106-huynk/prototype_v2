"""Máy GPU, với Vast.ai và máy thuê giả. Không test nào gọi ra mạng hay thuê máy thật."""

import asyncio
import base64
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import certifi
import httpx2
import pytest
from fastapi import FastAPI
from lecture_contract import Price
from lecture_core.ai.client import ModelClient
from lecture_core.ai.errors import CallError, Overloaded
from lecture_core.ai.gateway import Ai, Picture
from lecture_core.ai.models import AiCall
from lecture_core.config import Settings
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.errors import ApiError
from lecture_core.gpu import commands
from lecture_core.gpu.machine import LABEL, Gpu, GpuOff, Service
from lecture_core.gpu.watch import GpuWatch
from lecture_core.lessons.models import Lesson
from lecture_core.runs import service
from lecture_core.runs.context import RunContext
from lecture_core.runs.kinds import Lane, RunKind, RunKinds, RunResult
from lecture_core.runs.models import Run, Slot
from lecture_core.runs.worker import Worker
from pydantic import SecretStr
from sqlalchemy import select

from tests import fake
from tests.conftest import PASSWORD, NewUser

pytestmark = pytest.mark.anyio

KEY = "khoa-vast"
PAGE = Picture(b"anh", "image/png")


def offer(number: int) -> dict[str, Any]:
    return {"id": number, "gpu_name": "RTX A4000", "dph_total": 0.1, "geolocation": "Estonia, EE"}


def machine(number: int = 7, **changes: Any) -> dict[str, Any]:
    ports = {
        f"{port}/tcp": [{"HostIp": "0.0.0.0", "HostPort": f"4{port}"}] for port in (3001, 3002)
    }
    base = {
        "id": number,
        "label": LABEL,
        "gpu_name": "RTX A4000",
        "dph_total": 0.1,
        "start_date": 1_798_000_000.0,
        "actual_status": "running",
        "public_ipaddr": "8.8.4.4 ",
        "ports": ports,
    }
    return base | changes


class FakeVast:
    """Vast.ai và các máy đang thuê."""

    def __init__(self) -> None:
        self.machines: list[dict[str, Any]] = []
        self.offers = [offer(1), offer(2)]
        # Offer nào thuê không được thì trả mã này.
        self.refuse: dict[int, int] = {}
        self.new_machine: dict[str, Any] = {}
        self.vast_status = 200
        # Cổng của dịch vụ đã nạp xong model.
        self.ready = {"43001", "43002"}
        self.results: list[httpx2.Response | Exception] = []
        self.orders: list[dict[str, Any]] = []
        self.sent: list[httpx2.Request] = []
        self.searched = 0

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "8.8.4.4":
            return self._machine(request)
        if request.url.host == "logs.example.com":
            assert "authorization" not in request.headers
            return httpx2.Response(200, text="nhật ký của máy")
        assert request.url.host == "console.vast.ai"
        assert request.headers["authorization"] == f"Bearer {KEY}"
        path = request.url.path
        if path == "/static/jvastai_root.cer":
            with open(certifi.where()) as file:
                return httpx2.Response(200, text=file.read())
        if self.vast_status != 200:
            return httpx2.Response(self.vast_status)
        number = int(path.rstrip("/").split("/")[-1]) if path[-2].isdigit() else 0
        match request.method, path.split("/")[3]:
            case "GET", "instances":
                self.searched += 1
                assert LABEL in request.url.params["select_filters"]
                return httpx2.Response(200, json={"instances": self.machines})
            case "POST", "bundles":
                return httpx2.Response(200, json={"offers": self.offers})
            case "PUT", "asks":
                if number in self.refuse:
                    return httpx2.Response(self.refuse[number])
                self.orders.append(json.loads(request.content))
                self.machines.append(machine(**self.new_machine))
                return httpx2.Response(200, json={"success": True, "new_contract": 7})
            case "PUT", "instances":
                return httpx2.Response(200, json={"result_url": "https://logs.example.com/7"})
            case "DELETE", "instances":
                self.machines = [one for one in self.machines if one["id"] != number]
                return httpx2.Response(200, json={"success": True})
        raise AssertionError(request.url)

    def _machine(self, request: httpx2.Request) -> httpx2.Response:
        # Khóa tài khoản không bao giờ được tới máy thuê.
        assert KEY not in str(request.headers) + request.content.decode()
        assert request.url.scheme == "https"
        if request.method == "GET":
            return httpx2.Response(200 if str(request.url.port) in self.ready else 503)
        self.sent.append(request)
        reply = self.results.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def result(**data: Any) -> httpx2.Response:
    return httpx2.Response(200, json={"result": data})


@pytest.fixture
def vast() -> FakeVast:
    return FakeVast()


@pytest.fixture
async def gpu(vast: FakeVast) -> AsyncIterator[Gpu]:
    gpu = Gpu(SecretStr(KEY), httpx2.MockTransport(vast))
    yield gpu
    await gpu.close()


@pytest.fixture
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    async def sleep(_: float) -> None:
        pass

    monkeypatch.setattr(asyncio, "sleep", sleep)


# Trạng thái


async def test_chi_tinh_dich_vu_da_nap_xong(vast: FakeVast, gpu: Gpu) -> None:
    assert await gpu.ready() == frozenset()
    vast.machines = [machine(actual_status="loading", ports=None, public_ipaddr=None)]
    assert await gpu.ready() == frozenset()
    vast.machines = [machine()]
    vast.ready = {"43001"}
    assert await gpu.ready() == {Service.VOICE}
    vast.ready = {"43001", "43002"}
    assert await gpu.ready() == set(Service)


@pytest.mark.parametrize("address", ["10.0.0.5", "127.0.0.1", "169.254.169.254"])
async def test_khong_gui_bai_vao_mang_noi_bo(vast: FakeVast, gpu: Gpu, address: str) -> None:
    vast.machines = [machine(public_ipaddr=address)]
    assert await gpu.ready() == frozenset()
    with pytest.raises(GpuOff):
        await gpu.call(Service.OCR, {})


async def test_khong_hoi_duoc_vast_thi_coi_la_tat(
    clean_db: Settings, vast: FakeVast, gpu: Gpu
) -> None:
    settings = clean_db.model_copy(update={"vast_key": SecretStr(KEY)})
    watch = GpuWatch(settings, gpu)
    assert watch.ready == frozenset()
    vast.machines = [machine()]
    await watch.check()
    assert watch.ready == set(Service)
    vast.vast_status = 500
    await watch.check()
    assert watch.ready == frozenset()


async def test_ban_gia_va_ban_that(clean_db: Settings) -> None:
    assert GpuWatch(clean_db).ready == set(Service)
    real = clean_db.model_copy(update={"ai_key": SecretStr("khoa")})
    assert GpuWatch(real).ready == frozenset()


# Gửi việc

type NewAi = Callable[[UUID], Ai]


@pytest.fixture
def new_ai(app: FastAPI, gpu: Gpu) -> NewAi:
    settings = app.state.settings.model_copy(update={"vast_key": SecretStr(KEY)})
    return lambda run_id: Ai(settings, ModelClient(settings), app.state.sessions, run_id, gpu)


async def outcomes(app: FastAPI) -> list[str]:
    async with app.state.sessions() as db:
        calls = await db.scalars(select(AiCall).order_by(AiCall.created_at))
        return [f"{call.role} {call.outcome}" for call in calls]


async def test_doc_chu_va_giong_doc(app: FastAPI, vast: FakeVast, new_ai: NewAi) -> None:
    vast.machines = [machine()]
    speech = base64.b64encode(b"tieng").decode()
    vast.results = [result(markdown="# Bài 1"), result(markdown=""), result(audio_base64=speech)]
    ai = new_ai(uuid4())
    assert await ai.read_page(PAGE) == "# Bài 1"
    assert await ai.read_page(PAGE) == ""
    assert await ai.speak("Xin chào", "vi-female-1", 1.2) == b"tieng"
    assert [request.url.port for request in vast.sent] == [43002, 43002, 43001]
    bodies = [json.loads(request.content) for request in vast.sent]
    assert bodies[0] == {"image_base64": "YW5o"}
    assert bodies[2] == {"text": "Xin chào", "voice": "vi-female-1", "speed": 1.2}
    assert await outcomes(app) == ["ocr ok", "ocr ok", "voice ok"]
    # Địa chỉ được nhớ, không hỏi Vast trước mỗi câu.
    assert vast.searched == 2


@pytest.mark.usefixtures("no_wait")
async def test_loi_tam_thoi_thi_hoi_lai_dia_chi(
    app: FastAPI, vast: FakeVast, new_ai: NewAi
) -> None:
    vast.machines = [machine()]
    vast.results = [httpx2.ConnectError("x"), httpx2.Response(503), result(markdown="chữ")]
    assert await new_ai(uuid4()).read_page(PAGE) == "chữ"
    assert await outcomes(app) == ["ocr network", "ocr http_503", "ocr ok"]
    assert vast.searched == 3

    vast.results = [httpx2.ConnectError("x")] * 3
    with pytest.raises(Overloaded):
        await new_ai(uuid4()).read_page(PAGE)


@pytest.mark.parametrize(
    "reply", [httpx2.Response(500), httpx2.Response(401), result(error="nội dung bài")]
)
async def test_loi_cua_chinh_viec_do_thi_khong_gui_lai(
    vast: FakeVast, new_ai: NewAi, reply: httpx2.Response
) -> None:
    vast.machines = [machine()]
    vast.results = [reply]
    with pytest.raises(CallError) as error:
        await new_ai(uuid4()).read_page(PAGE)
    assert not error.value.temporary
    assert "nội dung bài" not in str(error.value)


# Lần chạy


async def read(ctx: RunContext) -> RunResult:
    return RunResult(data=await ctx.ai.read_page(PAGE))


READ = RunKind(
    name="read",
    slot=Slot.FREE,
    lane=Lane.READ,
    price=Price(cost=10),
    time_limit=timedelta(seconds=30),
    input=fake.Input,
    work=read,
    needs=frozenset({Service.OCR}),
)


@pytest.fixture
async def lesson(app: FastAPI, new_user: NewUser) -> Lesson:
    user = await new_user()
    async with app.state.sessions.begin() as db:
        await change_balance(db, user.id, EntryKind.GRANT, 10, reason="thử")
        lesson = Lesson(user_id=user.id, title="Bài")
        db.add(lesson)
    return lesson


async def test_may_tat_thi_khong_tru_credit(
    app: FastAPI, client: httpx2.AsyncClient, lesson: Lesson, vast: FakeVast, gpu: Gpu
) -> None:
    settings = app.state.settings.model_copy(update={"vast_key": SecretStr(KEY)})
    app.state.run_kinds = RunKinds([READ, fake.KINDS["write"]])
    app.state.gpu_watch = watch = GpuWatch(settings, gpu)
    await client.post("auth/login", json={"email": "co.lan@example.com", "password": PASSWORD})
    body = {"kind": "read", "expected_cost": 10, "request_id": str(uuid4())}

    async def costs() -> dict[str, str | None]:
        listed = (await client.get(f"lessons/{lesson.id}/costs")).json()
        return {item["kind"]: item["unavailable"] for item in listed}

    await watch.check()
    refused = await client.post(f"lessons/{lesson.id}/runs", json=body)
    assert (refused.status_code, refused.json()["code"]) == (503, "service_off")
    assert refused.json()["details"] == {"service": "ocr"}
    assert (await client.get("me")).json()["credit_balance"] == 10
    assert await costs() == {"read": refused.json()["message"], "write": None}

    vast.machines = [machine()]
    await watch.check()
    assert await costs() == {"read": None, "write": None}
    opened = await client.post(f"lessons/{lesson.id}/runs", json=body)
    assert opened.status_code == 202
    assert (await client.get("me")).json()["credit_balance"] == 0

    # Gửi lại cùng mã vẫn nhận lần chạy cũ, dù máy vừa tắt.
    vast.machines = []
    await watch.check()
    again = await client.post(f"lessons/{lesson.id}/runs", json=body)
    assert again.json()["id"] == opened.json()["id"]


async def test_may_bi_tra_giua_chung_thi_hoan_credit(app: FastAPI, lesson: Lesson) -> None:
    sessions = app.state.sessions
    settings = app.state.settings.model_copy(update={"ai_key": SecretStr("khoa")})
    worker = Worker(settings, sessions, RunKinds([READ]))
    async with sessions.begin() as db:
        args = (lesson.user_id, lesson.id, READ, fake.Input(), 10, uuid4())
        with pytest.raises(ApiError):
            await service.open_run(db, *args)
        await service.open_run(db, *args, ready=[Service.OCR])
    async with sessions.begin() as db:
        run = await service.claim(db, ["read"])
    assert run
    await worker.execute(run)
    async with sessions() as db:
        ended = await db.get_one(Run, run.id)
    assert (ended.status, ended.error_code, ended.refunded) == ("failed", "service_off", 10)
    assert ended.retries == 0


# Lệnh bật, tắt

type Command = Callable[[str], Awaitable[None]]


@pytest.fixture
def command(gpu: Gpu, monkeypatch: pytest.MonkeyPatch, no_wait: None) -> Command:
    monkeypatch.setattr(commands, "Gpu", lambda _: gpu)
    settings = Settings(vast_key=SecretStr(KEY))
    return lambda name: commands.run(settings, name, "ban-thu", 45)


async def test_bat_may(
    vast: FakeVast, command: Command, capsys: pytest.CaptureFixture[str]
) -> None:
    vast.refuse = {1: 410}
    await command("up")
    [order] = vast.orders
    assert order["image"].endswith(":ban-thu")
    assert order["env"]["IDLE_MINUTES"] == "45"
    assert KEY not in json.dumps(order)
    assert len(vast.machines) == 1
    assert "Sẵn sàng" in capsys.readouterr().out


async def test_da_co_may_thi_khong_thue_them(vast: FakeVast, command: Command) -> None:
    vast.machines = [machine()]
    await command("up")
    assert vast.orders == []
    assert len(vast.machines) == 1


@pytest.mark.parametrize("broken", [{"actual_status": "exited"}, {"actual_status": "loading"}])
async def test_bat_khong_len_thi_tra_may(
    vast: FakeVast,
    command: Command,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    broken: dict[str, str],
) -> None:
    monkeypatch.setattr(commands, "START_SECONDS", 0)
    vast.new_machine = broken
    with pytest.raises(SystemExit, match="Đã trả máy"):
        await command("up")
    assert vast.machines == []
    assert "nhật ký của máy" in capsys.readouterr().out


async def test_bam_dung_giua_chung_thi_tra_may(
    vast: FakeVast, command: Command, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def stopped(*_: Any) -> None:
        assert vast.machines
        raise asyncio.CancelledError

    monkeypatch.setattr(commands, "_wait_ready", stopped)
    with pytest.raises(asyncio.CancelledError):
        await command("up")
    assert vast.machines == []


@pytest.mark.parametrize(("status", "tried"), [(402, 1), (410, 2)])
async def test_khong_thue_duoc(
    vast: FakeVast, command: Command, status: int, tried: int, capsys: pytest.CaptureFixture[str]
) -> None:
    vast.refuse = {1: status, 2: status}
    with pytest.raises(SystemExit):
        await command("up")
    assert vast.orders == vast.machines == []
    assert capsys.readouterr().out.count("thử máy khác") == (2 if tried == 2 else 0)


async def test_tat_may(vast: FakeVast, command: Command) -> None:
    vast.machines = [machine(7), machine(8)]
    await command("down")
    assert vast.machines == []


async def test_khong_tra_duoc_thi_bao_ro(vast: FakeVast, command: Command) -> None:
    vast.machines = [machine()]
    vast.vast_status = 500
    with pytest.raises(SystemExit, match="CHƯA trả xong"):
        await command("down")


async def test_chua_dat_khoa() -> None:
    with pytest.raises(SystemExit, match="LECTURE_VAST_KEY"):
        await commands.run(Settings(), "up", "x", 60)
