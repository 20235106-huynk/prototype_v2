"""Cổng gọi model với máy chủ giả (spec/core/06, mục 2). Không test nào gọi ra mạng."""

import asyncio
import base64
import io
import json
import logging
import wave
from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi import FastAPI
from lecture_contract import Price
from lecture_core.accounts.models import User
from lecture_core.ai.answers import extract_json, response_format
from lecture_core.ai.client import ModelClient
from lecture_core.ai.errors import AiError, BadFormat, CallError, CostLimit, Overloaded
from lecture_core.ai.gateway import Ai, Picture
from lecture_core.ai.models import AiCall
from lecture_core.config import Settings, load_settings
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.lessons.models import Lesson
from lecture_core.runs import service
from lecture_core.runs.context import RunContext
from lecture_core.runs.kinds import Lane, RunKind, RunKinds, RunResult
from lecture_core.runs.models import Run, Slot
from lecture_core.runs.worker import Worker
from pydantic import BaseModel, Field
from sqlalchemy import select

from tests import fake
from tests.conftest import NewUser

pytestmark = pytest.mark.anyio

SECRET = "noi-dung-bai"


class Word(BaseModel):
    kind: Literal["word"] = "word"
    text: str = Field(max_length=20)


class Number(BaseModel):
    kind: Literal["number"] = "number"
    default: int = 0


class Answer(BaseModel):
    title: str
    items: list[Word | Number] = []


SAMPLE = Answer(title="Mẫu", items=[Word(text="một"), Number(default=2)])
GOOD = SAMPLE.model_dump_json()

type Reply = httpx2.Response | Exception | None


def chat(text: str | None, finish: str = "stop", cost: float | None = 0.01) -> httpx2.Response:
    usage = {"prompt_tokens": 100, "completion_tokens": 50}
    return httpx2.Response(
        200,
        json={
            "choices": [{"message": {"content": text}, "finish_reason": finish}],
            "usage": usage if cost is None else usage | {"cost": cost},
        },
    )


class Provider:
    """Máy chủ giả: trả lần lượt từng câu đã xếp sẵn. None là im lặng mãi."""

    def __init__(self) -> None:
        self.replies: list[Reply] = []
        self.requests: list[httpx2.Request] = []

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if reply is None:
            await asyncio.Event().wait()
        if isinstance(reply, Exception):
            raise reply
        assert isinstance(reply, httpx2.Response)
        return reply

    def body(self, index: int = -1) -> dict[str, Any]:
        body: dict[str, Any] = json.loads(self.requests[index].content)
        return body


@pytest.fixture
def provider() -> Provider:
    return Provider()


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Không đợi thật, chỉ ghi lại đã định đợi bao lâu."""
    found: list[float] = []

    async def sleep(seconds: float) -> None:
        found.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", sleep)
    return found


def real(settings: Settings, **changes: Any) -> Settings:
    return Settings.model_validate(
        settings.model_dump(exclude={"models"}) | {"ai_key": "khoa-chung"} | changes
    )


type NewAi = Callable[..., Ai]


@pytest.fixture
async def new_ai(app: FastAPI, provider: Provider, waits: list[float]) -> AsyncIterator[NewAi]:
    clients = []

    def make(run_id: UUID | None = None, **changes: Any) -> Ai:
        settings = real(app.state.settings, **changes)
        client = ModelClient(settings, httpx2.MockTransport(provider))
        clients.append(client)
        return Ai(settings, client, app.state.sessions, run_id or uuid4())

    yield make
    for client in clients:
        await client.close()


async def calls(app: FastAPI) -> list[AiCall]:
    async with app.state.sessions() as db:
        return list(await db.scalars(select(AiCall).order_by(AiCall.created_at)))


async def outcomes(app: FastAPI) -> list[str]:
    return [call.outcome for call in await calls(app)]


async def ask(ai: Ai) -> Answer:
    return await ai.ask("writer", "Soạn dàn ý.", SECRET, sample=SAMPLE)


async def test_goi_dung_va_ghi_so(app: FastAPI, provider: Provider, new_ai: NewAi) -> None:
    provider.replies = [chat(GOOD)]
    run_id = uuid4()
    assert await ask(new_ai(run_id)) == SAMPLE
    [call] = await calls(app)
    assert (call.run_id, call.role, call.outcome) == (run_id, "writer", "ok")
    assert (call.input_tokens, call.output_tokens, call.cost) == (100, 50, Decimal("0.01"))

    request = provider.requests[0]
    assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer khoa-chung"
    body = provider.body()
    assert body["max_tokens"] == 40_000
    system, user = body["messages"]
    assert SECRET not in system["content"]
    assert user == {"role": "user", "content": SECRET}


async def test_gui_anh(provider: Provider, new_ai: NewAi) -> None:
    provider.replies = [chat(GOOD)]
    content: list[str | Picture] = ["Trang 1", Picture(b"anh", "image/png")]
    await new_ai().ask("vision", "Xem ảnh.", content, sample=SAMPLE)
    assert provider.body()["messages"][1]["content"] == [
        {"type": "text", "text": "Trang 1"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,YW5o"}},
    ]


async def test_sai_mau_thi_gui_lai_mot_lan(
    app: FastAPI, provider: Provider, new_ai: NewAi, waits: list[float]
) -> None:
    wrong = '{"items": [{"kind": "word", "text": 5}]}'
    provider.replies = [chat(wrong), chat(f"<think>hừm</think>```json\n{GOOD}\n```")]
    assert await ask(new_ai()) == SAMPLE
    assert await outcomes(app) == ["bad_format", "ok"]
    *_, old, complaint = provider.body()["messages"]
    assert old == {"role": "assistant", "content": wrong}
    assert "title" in complaint["content"]
    assert waits == []


@pytest.mark.parametrize("text", ["không phải JSON", "", None, "[]"])
async def test_sai_mau_hai_lan_thi_bao_loi(
    app: FastAPI, provider: Provider, new_ai: NewAi, text: str | None
) -> None:
    provider.replies = [chat(text), chat(text)]
    with pytest.raises(BadFormat):
        await ask(new_ai())
    assert await outcomes(app) == ["bad_format", "bad_format"]


@pytest.mark.parametrize(
    ("finish", "outcome"), [("length", "cut_off"), ("content_filter", "refused")]
)
async def test_bi_cat_hoac_tu_choi_thi_khong_dung_phan_do(
    app: FastAPI, provider: Provider, new_ai: NewAi, finish: str, outcome: str
) -> None:
    provider.replies = [chat(GOOD, finish)]
    with pytest.raises(CallError, match=outcome):
        await ask(new_ai())
    [call] = await calls(app)
    assert (call.outcome, call.cost) == (outcome, Decimal("0.01"))  # hỏng vẫn mất tiền


def failed_midway(code: int) -> httpx2.Response:
    """OpenRouter trả 200 rồi mới báo lỗi trong thân."""
    choice = {"error": {"code": code}, "finish_reason": "error", "message": {"content": "{"}}
    return httpx2.Response(200, json={"choices": [choice]})


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        (httpx2.Response(429), "http_429"),
        (httpx2.Response(503), "http_503"),
        (httpx2.Response(402, headers={"retry-after": "5"}), "http_402"),
        (httpx2.Response(200, text="<html>"), "bad_reply"),
        (httpx2.Response(200, json={"choices": []}), "bad_reply"),
        (httpx2.Response(200, json={"error": {"code": 502}}), "http_502"),
        (failed_midway(502), "http_502"),
        (httpx2.ConnectError("x"), "network"),
        (httpx2.RemoteProtocolError("x"), "network"),
        (None, "timeout"),
    ],
)
async def test_loi_tam_thoi_thi_thu_lai(
    app: FastAPI, provider: Provider, new_ai: NewAi, waits: list[float], reply: Reply, outcome: str
) -> None:
    ai = new_ai(models={"writer": {"timeout_seconds": 0.05}})
    provider.replies = [reply, reply, chat(GOOD)]
    assert await ask(ai) == SAMPLE
    assert await outcomes(app) == [outcome, outcome, "ok"]
    assert 2 <= waits[0] < waits[1]

    provider.replies = [reply] * 3
    with pytest.raises(Overloaded):
        await ask(ai)
    assert provider.replies == []


@pytest.mark.parametrize(
    "reply",
    [
        httpx2.Response(400),
        httpx2.Response(401),
        httpx2.Response(402),
        httpx2.Response(429, headers={"x-should-retry": "false"}),
        failed_midway(403),
    ],
)
async def test_loi_khong_tu_het_thi_khong_thu_lai(
    provider: Provider, new_ai: NewAi, reply: Reply
) -> None:
    provider.replies = [reply]
    with pytest.raises(CallError, match="http_4"):
        await ask(new_ai())


async def test_doi_theo_loi_nha_cung_cap(
    provider: Provider, new_ai: NewAi, waits: list[float]
) -> None:
    provider.replies = [httpx2.Response(429, headers={"retry-after": "20"}), chat(GOOD)]
    await ask(new_ai())
    assert 20 <= waits[0] <= 25
    provider.replies = [httpx2.Response(429, headers={"retry-after": "60"})]
    with pytest.raises(Overloaded):
        await ask(new_ai())


async def test_cham_tran_tien(app: FastAPI, provider: Provider, new_ai: NewAi) -> None:
    run_id = uuid4()
    provider.replies = [chat(GOOD, cost=0.3), chat(GOOD, cost=0.3), chat(GOOD)]
    await ask(new_ai(run_id, run_cost_limit=0.5))
    # Lượt thử sau, ở worker khác, vẫn tính tiền của lượt trước.
    later = new_ai(run_id, run_cost_limit=0.5)
    await ask(later)
    with pytest.raises(CostLimit):
        await ask(later)
    assert len(provider.requests) == 2
    await ask(new_ai(run_cost_limit=0.5))  # lần chạy khác không bị ảnh hưởng


async def test_tinh_tien_khi_nha_cung_cap_khong_tra_gia(
    app: FastAPI, provider: Provider, new_ai: NewAi
) -> None:
    own = {"url": "https://ai.example/v1/", "key": "khoa-rieng", "model": "m"}
    provider.replies = [chat(GOOD, cost=None), chat(GOOD, cost=None)]
    await ask(new_ai(models={"writer": own | {"input_price": 1, "output_price": 2}}))
    await ask(new_ai(models={"writer": own}))
    assert [call.cost for call in await calls(app)] == [Decimal("0.0002"), None]
    request = provider.requests[0]
    assert str(request.url) == "https://ai.example/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer khoa-rieng"
    # Tham số riêng của OpenRouter không theo sang nhà cung cấp khác.
    assert provider.body().keys() == {"model", "max_tokens", "response_format", "messages"}


async def test_tao_hinh(app: FastAPI, provider: Provider, new_ai: NewAi) -> None:
    good = {"data": [{"b64_json": base64.b64encode(b"anh").decode()}], "usage": {"cost": 0.014}}
    provider.replies = [httpx2.Response(200, json={"data": []}), httpx2.Response(200, json=good)]
    assert await new_ai().draw("con mèo") == b"anh"
    assert provider.requests[0].url.path == "/api/v1/images/generations"
    assert await outcomes(app) == ["bad_reply", "ok"]


async def test_nhat_ky_khong_co_noi_dung(
    provider: Provider, new_ai: NewAi, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, "lecture_core")
    provider.replies = [chat(f'{{"title": ["{SECRET}"]}}'), chat(SECRET)]
    with pytest.raises(BadFormat) as error:
        await ask(new_ai())
    assert "bad_format" in caplog.text
    assert SECRET not in caplog.text + str(error.value)
    assert "khoa-chung" not in caplog.text


async def test_ban_gia_cho_moi_vai(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    ai = Ai(settings, ModelClient(settings), app.state.sessions, uuid4())
    for role in ("writer", "checker", "vision"):
        assert await ai.ask(role, "x", "y", sample=SAMPLE) == SAMPLE
    assert (await ai.draw("x")).startswith(b"\x89PNG")
    assert await ai.read_page(Picture(b"", "image/png"))
    with wave.open(io.BytesIO(await ai.speak("Xin chào các em", "nu"))) as file:
        assert 0.5 < file.getnframes() / file.getframerate() < 2
    found = await calls(app)
    assert {call.role for call in found} == {
        "writer", "checker", "vision", "image", "ocr", "voice",
    }  # fmt: skip
    assert {(call.model, call.cost) for call in found} == {("fake", Decimal(0))}


async def test_co_khoa_thi_khong_am_tham_dung_ban_gia(new_ai: NewAi) -> None:
    with pytest.raises(AiError):
        await new_ai().speak("x", "nu")
    with pytest.raises(AiError):
        await new_ai().read_page(Picture(b"", "image/png"))


def test_mau_cho_che_do_ep() -> None:
    shape = response_format(Answer, use_schema=True)["json_schema"]
    schema = shape["schema"]
    assert shape["strict"] is True
    assert schema["required"] == ["title", "items"]
    assert schema["additionalProperties"] is False
    number = schema["$defs"]["Number"]
    # `default` ở đây là tên trường, không phải từ khóa của JSON Schema.
    assert number["required"] == ["kind", "default"]
    assert "default" not in number["properties"]["default"]
    assert response_format(Answer, use_schema=False) == {"type": "json_object"}

    class Open(BaseModel):
        data: dict[str, Any]

    assert response_format(Open, use_schema=True) == {"type": "json_object"}


def test_lay_json_trong_cau_tra_loi() -> None:
    inside = '{"a": "```json {} ``` </think>"}'
    for text in (inside, f"<think>{{}}</think>\n{inside}", f"nghĩ</think>{inside}"):
        assert extract_json(text) == inside
    assert extract_json('Đây:\n```json\n{"a": 1}\n```') == '{"a": 1}'


def test_cau_hinh_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LECTURE_MODELS", '{"writer": {"model": "khac"}}')
    models = load_settings().models
    assert (models["writer"].model, models["writer"].json_schema) == ("khac", True)
    assert models["checker"].model != "khac"
    monkeypatch.setenv("LECTURE_MODELS", '{"writer": {"model": "m", "url": "https://x"}}')
    with pytest.raises(SystemExit, match="key riêng"):
        load_settings()
    monkeypatch.setenv("LECTURE_MODELS", '{"writter": {"model": "m"}}')
    with pytest.raises(SystemExit, match="writter"):
        load_settings()
    monkeypatch.setenv("LECTURE_MODELS", '{"writer": {"modle": "m", "key": "bi-mat"}}')
    with pytest.raises(SystemExit) as error:
        load_settings()
    assert "bi-mat" not in str(error.value)


async def test_cham_tran_thi_lan_chay_dung_va_hoan_credit(
    app: FastAPI, provider: Provider, new_user: NewUser
) -> None:
    async def work(ctx: RunContext) -> RunResult:
        for _ in range(5):
            await ask(ctx.ai)
        return RunResult()

    kind = RunKind(
        name="talk",
        slot=Slot.FREE,
        lane=Lane.COMPOSE,
        price=Price(cost=3),
        time_limit=fake.KINDS["write"].time_limit,
        input=fake.Input,
        work=work,
    )
    user: User = await new_user()
    sessions = app.state.sessions
    async with sessions.begin() as db:
        await change_balance(db, user.id, EntryKind.GRANT, 10, reason="thử")
        lesson = Lesson(user_id=user.id, title="Bài")
        db.add(lesson)
    settings = real(app.state.settings, run_cost_limit=0.02)
    async with sessions.begin() as db:
        run = await service.open_run(db, user.id, lesson.id, kind, fake.Input(), 3, uuid4())
    worker = Worker(settings, sessions, RunKinds([kind]))
    worker._models = ModelClient(settings, httpx2.MockTransport(provider))
    provider.replies = [chat(GOOD) for _ in range(5)]
    async with sessions.begin() as db:
        claimed = await service.claim(db, ["talk"])
    assert claimed
    await worker.execute(claimed)
    async with sessions() as db:
        run = await db.get_one(Run, run.id)
        assert (run.status, run.error_code, run.refunded) == ("failed", "cost_limit", 3)
    assert len(provider.requests) == 2
