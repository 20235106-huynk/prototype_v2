"""Từ chữ dán vào tới bộ slide, với AI giả (spec/core/01, mục 3; 06, mục 3 đến 5)."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi import FastAPI
from lecture_contract import TemporaryError
from lecture_core.ai.gateway import Ai
from lecture_core.compose import slides
from lecture_core.compose.kinds import create_kinds
from lecture_core.compose.outline import OutlineAnswer, share_minutes
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.lessons.models import Lesson
from lecture_core.materials.sections import LONG, split_sections
from lecture_core.packages.registry import Packages
from lecture_core.runs.models import RunPart
from lecture_core.runs.worker import Worker
from sqlalchemy import func, select

from tests import fake
from tests.conftest import PASSWORD, NewClient, NewUser

type Json = dict[str, Any]

TEXT = """# Nước quanh ta
Nước có ở sông, hồ và biển. Nước cũng có trong không khí!

Mọi sinh vật đều cần nước.

## Ba thể của nước
Nước có thể ở thể rắn, lỏng và khí.
"""


# Chia mục


def test_chia_muc_theo_tieu_de() -> None:
    found = split_sections("Lời đầu.\r\n\r\n" + TEXT + "\n# Tiêu đề trống\n")
    assert [(item.id, item.title) for item in found] == [
        ("sec_01", "Lời đầu."),
        ("sec_02", "Nước quanh ta"),
        ("sec_03", "Ba thể của nước"),
    ]
    assert found[1].text.endswith("không khí!\n\nMọi sinh vật đều cần nước.")


def test_muc_dai_thi_chia_theo_doan() -> None:
    paragraphs = [f"Đoạn {number} " + "a" * 1000 for number in range(7)]
    found = split_sections("# Dài\n" + "\n\n".join(paragraphs))
    assert "\n\n".join(item.text for item in found) == "\n\n".join(paragraphs)
    assert len(found) > 1 and all(len(item.text) <= LONG + 2 for item in found)
    assert {item.title for item in found} == {"Dài"}


@pytest.mark.parametrize("text", ["", " \n\n ", "# Chỉ có tiêu đề"])
def test_khong_co_noi_dung(text: str) -> None:
    assert split_sections(text) == []


@pytest.mark.parametrize(
    ("minutes", "total", "shared"),
    [
        ([10, 50, 30, 10], 45, [5, 22, 13, 5]),
        ([1, 1, 1], 5, [2, 2, 1]),
        ([300, 1], 10, [9, 1]),
        ([5, 5], 2, [1, 1]),
    ],
)
def test_chia_phut_dung_tong(minutes: list[int], total: int, shared: list[int]) -> None:
    assert share_minutes(minutes, total) == shared
    assert sum(shared) == total


# Cả đường đi


class Teacher:
    def __init__(self, client: httpx2.AsyncClient, app: FastAPI) -> None:
        self.client, self.app = client, app
        self.path = ""

    async def post(self, path: str, body: Json) -> httpx2.Response:
        return await self.client.post(path, json=body)

    async def create(self, **more: Any) -> httpx2.Response:
        material = await self.post("materials/text", {"name": "Bài đọc", "text": TEXT})
        body = {
            "material_id": material.json()["id"],
            "package": "sample",
            "lesson_type": "basic",
            "title": "Nước quanh ta",
            "grade": "4",
            "minutes": 35,
        }
        response = await self.post("lessons", body | more)
        if response.status_code == 201:
            self.path = f"lessons/{response.json()['id']}"
        return response

    async def open(self, kind: str, cost: int) -> httpx2.Response:
        body = {"kind": kind, "expected_cost": cost, "request_id": str(uuid4())}
        return await self.post(f"{self.path}/runs", body)

    async def run(self, kind: str, cost: int = 0) -> Json:
        """Mở việc rồi đợi nó kết thúc."""
        opened = await self.open(kind, cost)
        assert opened.status_code == 202, opened.text
        for _ in range(200):
            run: Json = (await self.client.get(f"runs/{opened.json()['id']}")).json()
            if run["status"] not in ("queued", "running"):
                return run
            await asyncio.sleep(0.05)
        raise AssertionError("việc chạy quá lâu")

    async def read(self) -> Json:
        found: Json = (await self.client.get(self.path)).json()
        return found

    async def balance(self) -> int:
        return int((await self.client.get("me")).json()["credit_balance"])


@pytest.fixture
async def teacher(app: FastAPI, client: httpx2.AsyncClient, new_user: NewUser) -> Teacher:
    user = await new_user()
    async with app.state.sessions.begin() as db:
        await change_balance(db, user.id, EntryKind.GRANT, 20)
    await client.post("auth/login", json={"email": "co.lan@example.com", "password": PASSWORD})
    state = app.state
    state.run_kinds = create_kinds(state.settings, state.packages, state.blocks)
    return Teacher(client, app)


@pytest.fixture
async def worker(teacher: Teacher) -> AsyncIterator[None]:
    state, stop = teacher.app.state, asyncio.Event()
    running = Worker(state.settings, state.sessions, state.run_kinds, fake.TIMING).run(stop)
    task = asyncio.create_task(running)
    yield
    stop.set()
    await task


@pytest.mark.anyio
@pytest.mark.usefixtures("worker")
async def test_tu_chu_dan_vao_toi_slide(teacher: Teacher) -> None:
    created = await teacher.create()
    assert created.status_code == 201, created.text
    lesson = await teacher.read()
    assert [item["id"] for item in lesson["material"]["sections"]] == ["sec_01", "sec_02"]
    assert lesson["options"] == {"pace": "normal", "homework": False, "cards": 4}
    assert (lesson["outline"], lesson["deck"]) == (None, None)

    assert (await teacher.run("outline"))["status"] == "completed"
    lesson = await teacher.read()
    sections = lesson["outline"]["sections"]
    assert [item["activity"] for item in sections] == ["start", "learn", "train", "use"]
    assert sum(item["minutes"] for item in sections) == 35
    assert lesson["outline_stale"] is False

    assert (await teacher.run("slides", 10))["status"] == "completed"
    assert await teacher.balance() == 10
    lesson = await teacher.read()
    deck = lesson["deck"]
    assert deck["stale"] is False
    assert [item["section_id"] for item in deck["slides"]] == sorted(
        item["section_id"] for item in deck["slides"]
    )
    assert {item["section_id"] for item in deck["slides"]} == {item["id"] for item in sections}
    assert {item["rev"] for item in deck["slides"]} == {lesson["content_version"]}
    assert {item["trust"] for item in deck["slides"]} == {"needs_review"}
    assert all(block["readable"] for item in deck["slides"] for block in item["blocks"])
    texts = "\n".join(block["text"] for item in deck["slides"] for block in item["blocks"])
    assert "Nước có ở sông, hồ và biển." in texts

    # Soạn lại: bộ cũ được giữ.
    await teacher.run("slides", 10)
    async with teacher.app.state.sessions() as db:
        row = await db.get_one(Lesson, UUID(lesson["id"]))
        assert row.previous_deck and row.deck
        old, new = (
            [item["id"] for item in side["slides"]] for side in (row.previous_deck, row.deck)
        )
    assert old == [item["id"] for item in deck["slides"]]
    assert set(old).isdisjoint(new)


@pytest.mark.anyio
@pytest.mark.usefixtures("worker")
async def test_loi_giua_chung_thi_hoan_va_giu_bai(
    teacher: Teacher, monkeypatch: pytest.MonkeyPatch
) -> None:
    await teacher.create()
    await teacher.run("outline")
    await teacher.run("slides", 10)
    before = await teacher.read()
    real = slides.sample

    def broken(source: Any, section: Any, blocks: Any) -> Any:
        answer = real(source, section, blocks)
        if section.id == "p3":
            answer.slides[0].blocks[0].data = {"lines": []}
        return answer

    monkeypatch.setattr(slides, "sample", broken)
    failed = await teacher.run("slides", 10)
    assert (failed["status"], failed["refunded"]) == ("failed", 10)
    assert await teacher.balance() == 10
    assert await teacher.read() == before


@pytest.mark.anyio
@pytest.mark.usefixtures("worker")
async def test_loi_tam_thoi_thi_khong_soan_lai_phan_da_xong(
    teacher: Teacher, monkeypatch: pytest.MonkeyPatch
) -> None:
    await teacher.create()
    await teacher.run("outline")
    asked: list[str] = []
    real = Ai.ask

    async def ask(self: Ai, role: Any, instructions: str, content: Any, *, sample: Any) -> Any:
        name = next(line for line in content.split("\n") if line.startswith("Phần cần soạn"))
        asked.append(name.split(",")[0])
        if "Luyện tập" in name and asked.count(asked[-1]) == 1:
            # Để các phần khác kịp xong.
            await asyncio.sleep(0.3)
            raise TemporaryError("quá tải")
        return await real(self, role, instructions, content, sample=sample)

    monkeypatch.setattr(Ai, "ask", ask)
    assert (await teacher.run("slides", 10))["status"] == "completed"
    # Chỉ phần lỗi được hỏi lại.
    assert len(asked) == 5 and asked.count("Phần cần soạn: Luyện tập") == 2
    assert await teacher.balance() == 10
    async with teacher.app.state.sessions() as db:
        assert await db.scalar(select(func.count()).select_from(RunPart)) == 4


@pytest.mark.anyio
@pytest.mark.usefixtures("worker")
async def test_ai_tra_ma_muc_la_va_so_phut_lech(
    teacher: Teacher, monkeypatch: pytest.MonkeyPatch
) -> None:
    await teacher.create(minutes=40)
    answer = OutlineAnswer.model_validate(
        {
            "sections": [
                {
                    "name": name,
                    "activity": name,
                    "minutes": 30,
                    "goals": ["Hiểu bài"],
                    "sources": ["sec_02", "sec_99", "sec_02"],
                }
                for name in ("start", "learn")
            ]
        }
    )

    async def ask(*_: Any, **__: Any) -> OutlineAnswer:
        return answer

    monkeypatch.setattr(Ai, "ask", ask)
    await teacher.run("outline")
    sections = (await teacher.read())["outline"]["sections"]
    assert [item["minutes"] for item in sections] == [20, 20]
    assert [item["sources"] for item in sections] == [["sec_02"], ["sec_02"]]


@pytest.mark.anyio
async def test_chua_du_dieu_kien(teacher: Teacher) -> None:
    await teacher.create()
    refused = await teacher.open("slides", 10)
    assert (refused.status_code, refused.json()["code"]) == (409, "not_ready")
    state = teacher.app.state
    state.run_kinds = create_kinds(state.settings, Packages(), state.blocks)
    refused = await teacher.open("outline", 0)
    assert (refused.status_code, refused.json()["code"]) == (409, "package_unavailable")
    assert await teacher.balance() == 20


@pytest.mark.anyio
async def test_tao_bai_sai(teacher: Teacher, new_client: NewClient, new_user: NewUser) -> None:
    cases: list[tuple[Json, str]] = [
        ({"package": "la"}, "package"),
        ({"lesson_type": "la"}, "lesson_type"),
        ({"title": "  "}, "title"),
        ({"minutes": 0}, "minutes"),
    ]
    for wrong, at in cases:
        response = await teacher.create(**wrong)
        assert response.status_code == 422
        assert response.json()["details"]["fields"][0]["at"] == ["body", at]
    assert (await teacher.create(material_id=str(uuid4()))).status_code == 404
    empty = await teacher.post("materials/text", {"name": "Rỗng", "text": "# Tiêu đề"})
    assert empty.json()["details"]["fields"][0]["type"] == "empty_text"

    # Tài liệu và bài của người khác.
    mine = await teacher.post("materials/text", {"name": "Của tôi", "text": "Chữ"})
    await teacher.create()
    await new_user("khac@example.com")
    other = Teacher(new_client(), teacher.app)
    await other.post("auth/login", {"email": "khac@example.com", "password": PASSWORD})
    assert (await other.create(material_id=mine.json()["id"])).status_code == 404
    assert (await other.client.get("lessons")).json()["items"] == []
    assert [item["title"] for item in (await teacher.client.get("lessons")).json()["items"]] == [
        "Nước quanh ta"
    ]
