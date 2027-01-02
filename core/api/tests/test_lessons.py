"""Nội dung bài và cách lưu (spec/core/04, mục 5 đến 9 và 11; 08, mục 3)."""

import asyncio
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi import FastAPI
from lecture_contract import BlockType, Data, FileRef, Price, Step
from lecture_core.files.models import File
from lecture_core.files.models import FileRef as UsedFile
from lecture_core.lessons import stale
from lecture_core.lessons.blocks import Blocks
from lecture_core.lessons.content import Section
from lecture_core.lessons.models import Lesson
from lecture_core.runs.kinds import LOCK_ALL, Lane, Locks, RunKind, RunKinds
from lecture_core.runs.models import Run, RunStatus, Slot
from sqlalchemy import select

from tests import fake
from tests.conftest import PASSWORD, NewUser

pytestmark = pytest.mark.anyio

type Json = dict[str, Any]


class Line(Data):
    id: str
    text: str
    answer: bool = False


class Quiz(Data):
    """Khối thử: mỗi dòng là một bước, có thể kèm một hình."""

    lines: list[Line]
    picture: FileRef | None = None


QUIZ = BlockType(
    name="demo.quiz",
    version=1,
    model=Quiz,
    text=lambda quiz: "\n".join(line.text for line in quiz.lines),
    steps=lambda quiz: [Step(id=line.id, answer=line.answer) for line in quiz.lines],
    example=Quiz(lines=[Line(id="a", text="Một")]),
)


class NewLine(Line):
    hint: str


class NewQuiz(Data):
    lines: list[NewLine]
    picture: FileRef | None = None


def add_hint(version: int, data: Json) -> Json:
    assert version == 1
    return {**data, "lines": [{**line, "hint": "gợi ý"} for line in data["lines"]]}


# Phiên bản sau: thêm trường bắt buộc và đổi cách viết bản chữ.
NEW_QUIZ = BlockType(
    name="demo.quiz",
    version=2,
    model=NewQuiz,
    text=lambda quiz: "\n".join(f"{line.text} ({line.hint})" for line in quiz.lines),
    steps=lambda quiz: [Step(id=line.id) for line in quiz.lines],
    example=NewQuiz(lines=[]),
    upgrade=add_hint,
)


def quiz(*lines: str, block: str = "b1", picture: str | None = None, **more: Any) -> Json:
    data: Json = {"lines": [{"id": line, "text": f"Dòng {line}"} for line in lines]}
    if picture:
        data["picture"] = picture
    return {"id": block, "type": "demo.quiz", "v": 1, "zone": "main", "data": data} | more


def slide(slide_id: str, *blocks: Json, **more: Any) -> Json:
    base = {
        "id": slide_id,
        "section_id": None,
        "title": f"Slide {slide_id}",
        "layout": "one",
        "blocks": list(blocks),
        "notes": "",
        "hidden_in_video": False,
    }
    return base | more


def say(part: str, step: str | None, **more: Any) -> Json:
    piece = {"text": "Chào", "spoken": None, "language": "vi", "speaker": "teacher", "speed": 1}
    return {"kind": "say", "id": part, "step": step, "pieces": [piece | more]}


class Teacher:
    """Một giáo viên đang mở một bài có slide s1, s2, s3."""

    def __init__(self, client: httpx2.AsyncClient, app: FastAPI, lesson: Lesson) -> None:
        self.client, self.app, self.lesson_id = client, app, lesson.id
        self.user_id = lesson.user_id
        self.path = f"lessons/{lesson.id}"

    async def patch(self, **change: Any) -> httpx2.Response:
        return await self.client.patch(f"{self.path}/deck", json=change)

    async def read(self) -> Json:
        response = await self.client.get(self.path)
        assert response.status_code == 200, response.text
        found: Json = response.json()
        return found

    async def slides(self) -> dict[str, Json]:
        return {item["id"]: item for item in (await self.read())["deck"]["slides"]}

    async def change(self, slide: Json, rev: int | None = None) -> httpx2.Response:
        if rev is None:
            rev = (await self.slides())[slide["id"]]["rev"]
        return await self.patch(changed=[{"rev": rev, "slide": slide}])

    async def saved(self, slide: Json) -> Json:
        response = await self.change(slide)
        assert response.status_code == 200, response.text
        [found] = response.json()["slides"]
        return dict(found)

    async def add_file(self, user_id: UUID | None = None) -> str:
        async with self.app.state.sessions.begin() as db:
            file = File(
                id=uuid4(),
                user_id=user_id or self.user_id,
                key=str(uuid4()),
                media_type="image/png",
                size=1,
                sha256="x",
            )
            db.add(file)
        return str(file.id)

    async def used(self) -> set[str]:
        async with self.app.state.sessions() as db:
            return {str(item) for item in await db.scalars(select(UsedFile.file_id))}

    async def row(self) -> Lesson:
        async with self.app.state.sessions() as db:
            lesson: Lesson = await db.get_one(Lesson, self.lesson_id)
            return lesson

    async def edit_row(self, work: Callable[[Lesson], None]) -> None:
        async with self.app.state.sessions.begin() as db:
            work(await db.get_one(Lesson, self.lesson_id))


@pytest.fixture
async def teacher(app: FastAPI, client: httpx2.AsyncClient, new_user: NewUser) -> Teacher:
    user = await new_user()
    app.state.blocks = Blocks([QUIZ])
    async with app.state.sessions.begin() as db:
        lesson = Lesson(user_id=user.id, title="Bài", deck={"slides": [], "source": ""})
        db.add(lesson)
    await client.post("auth/login", json={"email": "co.lan@example.com", "password": PASSWORD})
    teacher = Teacher(client, app, lesson)
    names = ["s1", "s2", "s3"]
    added = [
        {"after": names[index - 1] if index else None, "slide": slide(name, quiz("a", "b"))}
        for index, name in enumerate(names)
    ]
    assert (await teacher.patch(added=added)).status_code == 200
    return teacher


def fields(response: httpx2.Response) -> list[tuple[list[Any], str]]:
    assert response.status_code == 422, response.text
    return [(item["at"], item["type"]) for item in response.json()["details"]["fields"]]


# Lưu


async def test_may_chu_tinh_ban_chu_va_buoc(teacher: Teacher) -> None:
    block = quiz("a", "b")
    block["data"]["lines"][1]["answer"] = True
    sent = slide("s1", block | {"text": "giả", "files": ["x"], "steps": []}, quiz("a", block="b2"))
    found = await teacher.saved(sent | {"rev": 99, "trust": "grounded", "previous": {"x": 1}})
    assert [item["text"] for item in found["blocks"]] == ["Dòng a\nDòng b", "Dòng a"]
    assert found["steps"] == [
        {"id": "b1.a", "answer": False},
        {"id": "b1.b", "answer": True},
        {"id": "b2.a", "answer": False},
    ]
    assert (found["rev"], found["trust"], found["has_previous"]) == (2, "manual", False)
    assert (await teacher.slides())["s1"] == found


async def test_hai_noi_sua_hai_slide(teacher: Teacher) -> None:
    old = await teacher.slides()
    for name in ("s1", "s2"):
        new = slide(name, quiz("a"), title=f"Mới {name}")
        assert (await teacher.change(new, rev=old[name]["rev"])).status_code == 200
    now = await teacher.slides()
    assert [item["title"] for item in now.values()] == ["Mới s1", "Mới s2", "Slide s3"]
    assert now["s3"] == old["s3"]


async def test_hai_noi_sua_cung_slide(teacher: Teacher) -> None:
    rev = (await teacher.slides())["s1"]["rev"]
    first = await teacher.saved(slide("s1", title="Nơi một"))
    changed = [{"rev": rev, "slide": slide("s1", title="Nơi hai")}]
    added = [{"after": None, "slide": slide("s9")}]
    refused = await teacher.patch(changed=changed, added=added)
    assert (refused.status_code, refused.json()["code"]) == (409, "version_conflict")
    assert refused.json()["details"]["slides"] == [{"id": "s1", "slide": first}]
    # Không lưu gì, kể cả slide không trùng.
    now = await teacher.read()
    assert now["deck"]["slides"][0]["title"] == "Nơi một"
    assert (len(now["deck"]["slides"]), now["content_version"]) == (3, 2)


async def test_luu_dung_cung_luc(teacher: Teacher) -> None:
    for turn in range(5):
        now = await teacher.slides()
        sent = [("s1", "một"), ("s1", "hai"), ("s2", "ba"), ("s3", "bốn")]
        results = await asyncio.gather(
            *(
                teacher.change(slide(name, title=f"{title} {turn}"), rev=now[name]["rev"])
                for name, title in sent
            )
        )
        codes = [response.status_code for response in results]
        assert (sorted(codes[:2]), codes[2:]) == ([200, 409], [200, 200])
        won = sent[codes.index(200)][1]
        titles = [item["title"] for item in (await teacher.slides()).values()]
        assert titles == [f"{title} {turn}" for title in (won, "ba", "bốn")]


async def test_xoa_roi_them_lai_khong_trung_so_ban(teacher: Teacher) -> None:
    old = (await teacher.slides())["s1"]
    assert (await teacher.patch(deleted=[{"id": "s1", "rev": old["rev"]}])).status_code == 200
    gone = await teacher.change(slide("s1"), rev=old["rev"])
    assert gone.json()["details"]["slides"] == [{"id": "s1", "slide": None}]
    assert gone.json()["details"]["order"] == ["s2", "s3"]
    await teacher.patch(added=[{"after": None, "slide": slide("s1", title="Lấy lại")}])
    # Thẻ trình duyệt khác vẫn giữ bản trước khi xóa.
    assert (await teacher.change(slide("s1"), rev=old["rev"])).status_code == 409


async def test_them_xoa_sap_xep_cung_luc(teacher: Teacher) -> None:
    rev = (await teacher.slides())["s2"]["rev"]
    added = [{"after": "s1", "slide": slide("s4")}, {"after": "s4", "slide": slide("s5")}]
    gone = [{"id": "s2", "rev": rev}]
    assert (await teacher.patch(added=added, deleted=gone)).status_code == 200
    assert list(await teacher.slides()) == ["s1", "s4", "s5", "s3"]

    before = await teacher.slides()
    assert (await teacher.patch(order=["s3", "s5", "s4", "s1"])).status_code == 200
    assert list(await teacher.slides()) == ["s3", "s5", "s4", "s1"]
    assert await teacher.slides() == before  # đổi thứ tự không đổi số bản

    for order in (["s3"], ["s3", "s5", "s4", "s1", "s2"], ["s3", "s3", "s4", "s1"]):
        refused = await teacher.patch(order=order)
        assert refused.status_code == 409
        assert refused.json()["details"]["order"] == ["s3", "s5", "s4", "s1"]
    lost = await teacher.patch(added=[{"after": "s2", "slide": slide("s6")}])
    assert lost.status_code == 409


async def test_khong_doi_gi_thi_khong_tang_so_ban(teacher: Teacher) -> None:
    for change in ({}, {"order": ["s1", "s2", "s3"]}):
        assert (await teacher.patch(**change)).json()["content_version"] == 1


async def test_bai_cua_nguoi_khac(
    teacher: Teacher, new_client: Callable[[], httpx2.AsyncClient], new_user: NewUser
) -> None:
    await new_user("khac@example.com")
    other = new_client()
    await other.post("auth/login", json={"email": "khac@example.com", "password": PASSWORD})
    outline = {"rev": None, "sections": [section("p1")]}
    for response in (
        await other.get(teacher.path),
        await other.patch(f"{teacher.path}/deck", json={}),
        await other.put(f"{teacher.path}/outline", json=outline),
    ):
        assert response.status_code == 404


async def test_bai_chua_co_slide(teacher: Teacher) -> None:
    await teacher.edit_row(lambda lesson: setattr(lesson, "deck", None))
    assert (await teacher.patch(order=[])).json()["code"] == "not_ready"
    assert (await teacher.read())["deck"] is None


# Kiểm và giới hạn


async def test_chi_ro_moi_cho_sai(teacher: Teacher) -> None:
    wrong = quiz("a", block="b2", zone="left")
    wrong["data"]["lines"][0]["text"] = 5
    change = [
        {"rev": 1, "slide": slide("s1", quiz("a"), wrong, section_id="la")},
        {"rev": 1, "slide": slide("s2", quiz("a", "a"), quiz("c", type="demo.la"))},
    ]
    new = [{"after": None, "slide": slide("s4", quiz("a", v=2), quiz("a"))}]
    first, second = (["body", "changed", index, "slide"] for index in (0, 1))
    assert fields(await teacher.patch(changed=change, added=new)) == [
        ([*first, "section_id"], "unknown_section"),
        ([*first, "blocks", 1, "zone"], "unknown_zone"),
        ([*first, "blocks", 1, "data", "lines", 0, "text"], "string_type"),
        ([*second, "blocks"], "repeated_id"),
        ([*second, "blocks", 0, "data"], "repeated_step"),
        ([*second, "blocks", 1, "type"], "unknown_block"),
        (["body", "added", 0, "slide", "blocks"], "repeated_id"),
        (["body", "added", 0, "slide", "blocks", 0, "v"], "unknown_version"),
    ]
    assert (await teacher.read())["content_version"] == 1


async def test_qua_gioi_han(teacher: Teacher) -> None:
    at = ["body", "changed", 0, "slide", "blocks"]
    many = [quiz(block=f"b{number}") for number in range(7)]
    assert fields(await teacher.change(slide("s1", *many))) == [(at, "too_many_blocks")]
    lines = [f"l{number}" for number in range(11)]
    both = slide("s1", quiz(*lines[:10]), quiz(*lines, block="b2"))
    assert fields(await teacher.change(both)) == [(at, "too_many_steps")]
    fits = slide("s1", quiz(*lines[:10]), quiz(*lines[:10], block="b2"))
    assert (await teacher.change(fits)).status_code == 200

    added = [{"after": None, "slide": slide(f"n{number}")} for number in range(58)]
    refused = await teacher.patch(added=added)
    assert fields(refused) == [(["body", "added"], "too_many_slides")]
    assert "60 slide" in refused.json()["message"]
    assert (await teacher.patch(added=added[:57])).status_code == 200


async def test_trung_ma_trong_mot_yeu_cau(teacher: Teacher) -> None:
    twice = [{"rev": 1, "slide": slide("s1")}]
    found = fields(await teacher.patch(changed=twice, deleted=[{"id": "s1", "rev": 1}]))
    assert found == [(["body"], "repeated_id")]


async def test_code_cua_package_nem_loi(teacher: Teacher, caplog: pytest.LogCaptureFixture) -> None:
    def broken(quiz: Quiz) -> str:
        raise RuntimeError(quiz.lines[0].text)

    teacher.app.state.blocks = Blocks(
        [BlockType(name="demo.quiz", version=1, model=Quiz, text=broken, example=QUIZ.example)]
    )
    found = (await teacher.slides())["s1"]["blocks"][0]
    assert (found["readable"], found["text"]) == (False, "Dòng a\nDòng b")
    new = {"after": None, "slide": slide("s4", quiz("a"))}
    at = ["body", "added", 0, "slide", "blocks", 0]
    assert fields(await teacher.patch(added=[new])) == [(at, "block_failed")]
    assert "Dòng a" not in caplog.text


# Package bị gỡ, khối nâng phiên bản


async def test_khoi_cua_package_da_go(teacher: Teacher) -> None:
    picture = await teacher.add_file()
    await teacher.saved(slide("s1", quiz("a", picture=picture), quiz("b", block="b2")))
    before = (await teacher.row()).deck
    assert before
    teacher.app.state.blocks = Blocks()

    shown = (await teacher.slides())["s1"]
    assert [item["readable"] for item in shown["blocks"]] == [False, False]
    assert shown["blocks"][0]["text"] == "Dòng a"
    assert [step["id"] for step in shown["steps"]] == ["b1.a", "b2.b"]

    # Sửa slide khác, và sửa chính slide đó: dữ liệu của khối không đổi dù trình duyệt gửi gì.
    await teacher.saved(slide("s2", title="Khác"))
    changed = quiz("hong", zone="left")
    found = await teacher.saved(slide("s1", changed, layout="two", title="Tiêu đề mới"))
    assert (found["title"], found["blocks"][0]["text"]) == ("Tiêu đề mới", "Dòng a")
    after = (await teacher.row()).deck
    assert after
    assert after["slides"][0]["blocks"] == [before["slides"][0]["blocks"][0] | {"zone": "left"}]
    assert after["slides"][2] == before["slides"][2]
    assert await teacher.used() == {picture}
    # Không thêm được khối mới của package đã gỡ.
    added = [{"after": None, "slide": slide("s4", quiz("a"))}]
    assert fields(await teacher.patch(added=added))[0][1] == "unknown_block"


async def test_nang_phien_ban_khoi(teacher: Teacher) -> None:
    await teacher.saved(slide("s1", quiz("a"), scene={"parts": [say("p1", "b1.a")]}))
    before = await teacher.row()
    teacher.app.state.blocks = Blocks([NEW_QUIZ])
    shown = (await teacher.slides())["s1"]
    [block] = shown["blocks"]
    assert (block["v"], block["readable"]) == (2, True)
    assert block["data"]["lines"][0]["hint"] == "gợi ý"
    # Nâng phiên bản đổi bản chữ nhưng không làm cảnh thành cũ, và chưa ghi gì.
    assert shown["scene_stale"] is False
    assert (await teacher.row()).deck == before.deck

    # Trang mở từ trước khi nâng vẫn gửi dữ liệu bản cũ.
    found = await teacher.saved(slide("s1", quiz("a")))
    assert (found["blocks"][0]["v"], found["scene_stale"]) == (2, False)
    deck = (await teacher.row()).deck
    assert deck
    assert [item["blocks"][0]["v"] for item in deck["slides"]] == [2, 1, 1]


async def test_nang_loi_thi_giu_du_lieu_goc(teacher: Teacher) -> None:
    def broken(_: int, data: Json) -> Json:
        return {"sai": data}

    before = (await teacher.row()).deck
    assert before
    broken_type = BlockType(
        name="demo.quiz",
        version=2,
        model=NewQuiz,
        text=NEW_QUIZ.text,
        example=NEW_QUIZ.example,
        upgrade=broken,
    )
    teacher.app.state.blocks = Blocks([broken_type])
    found = await teacher.saved(slide("s1", quiz("z")))
    assert (found["blocks"][0]["readable"], found["blocks"][0]["text"]) == (
        False,
        "Dòng a\nDòng b",
    )
    after = (await teacher.row()).deck
    assert after and after["slides"][0]["blocks"] == before["slides"][0]["blocks"]


def test_khoi_phien_ban_moi_phai_co_ham_nang() -> None:
    with pytest.raises(ValueError, match="upgrade"):
        BlockType(name="x", version=2, model=Quiz, text=str, example=QUIZ.example)


# Cảnh


async def test_mat_buoc_thi_don_loi_ve_buoc_truoc(teacher: Teacher) -> None:
    parts = [say("p0", None), say("p1", "b1.a"), say("p2", "b1.b"), say("p3", "b1.c")]
    blocks = quiz("a", "b", "c")
    await teacher.saved(slide("s1", blocks))
    found = await teacher.saved(slide("s1", blocks, scene={"parts": parts}))
    assert (found["scene_stale"], found["scene"]["needs_review"]) == (False, False)
    assert found["scene"]["steps"] == ["b1.a", "b1.b", "b1.c"]

    # Chỉ sửa slide, không gửi cảnh.
    found = await teacher.saved(slide("s1", quiz("a", "c")))
    steps = [(part["id"], part["step"]) for part in found["scene"]["parts"]]
    assert steps == [("p0", None), ("p1", "b1.a"), ("p2", "b1.a"), ("p3", "b1.c")]
    assert (found["scene_stale"], found["scene"]["needs_review"]) == (True, True)

    found = await teacher.saved(slide("s1", quiz("c")))
    assert [part["step"] for part in found["scene"]["parts"]] == [None, None, None, "b1.c"]
    assert found["scene"]["steps"] == ["b1.c"]


async def test_canh_cu_khi_nao(teacher: Teacher) -> None:
    await teacher.saved(slide("s1", quiz("a", "b"), scene={"parts": [say("p1", "b1.a")]}))
    same = slide("s1", quiz("a", "b"), notes="Ghi chú", hidden_in_video=True)
    assert (await teacher.saved(same))["scene_stale"] is False
    assert (await teacher.saved(slide("s1", quiz("a", "b"), title="Khác")))["scene_stale"] is True
    # Sửa một câu không làm cả cảnh hết cũ; trả chữ về như cũ thì hết.
    edited = slide("s1", quiz("a", "b"), title="Khác", scene={"parts": [say("p2", "b1.b")]})
    assert (await teacher.saved(edited))["scene_stale"] is True
    assert (await teacher.saved(slide("s1", quiz("a", "b"))))["scene_stale"] is False
    assert (await teacher.saved(slide("s1", quiz("a"), scene=None)))["scene"] is None


async def test_canh_gui_cung_luc_voi_slide(teacher: Teacher) -> None:
    """Trình duyệt chưa biết bước nào vừa mất, nên bước cũ vẫn nhận rồi dồn lại."""
    parts = [say("p1", "b1.a"), say("p2", "b1.b"), say("p3", "b1.c")]
    found = await teacher.saved(slide("s1", quiz("a", "c"), scene={"parts": parts}))
    assert [part["step"] for part in found["scene"]["parts"]] == ["b1.a", "b1.a", "b1.c"]
    assert found["scene"]["needs_review"] is True


async def test_canh_sai(teacher: Teacher) -> None:
    parts = [say("p1", "b1.la"), say("p1", None, speaker="nam")]
    at = ["body", "changed", 0, "slide", "scene", "parts"]
    wrong = slide("s1", quiz("a"), scene={"parts": parts})
    assert fields(await teacher.change(wrong)) == [
        (at, "repeated_id"),
        ([*at, 0, "step"], "unknown_step"),
        ([*at, 1, "pieces"], "unknown_speaker"),
    ]
    clip = {"kind": "clip", "id": "p1", "step": None, "file": str(uuid4()), "text": ""}
    backwards = slide("s1", scene={"parts": [clip | {"start": 3, "end": 2}]})
    assert fields(await teacher.change(backwards))[0][1] == "value_error"

    speaker = {"id": "nam", "name": "Nam", "voice": "v1"}
    await teacher.edit_row(lambda lesson: setattr(lesson, "speakers", [speaker]))
    good = slide("s1", scene={"parts": [say("p1", None, speaker="nam")]})
    assert (await teacher.change(good)).status_code == 200


# File


async def test_file_dang_dung(teacher: Teacher) -> None:
    picture, sound, other = [await teacher.add_file() for _ in range(3)]
    clip = {"kind": "clip", "id": "p1", "step": None, "file": sound, "start": 0, "end": 2}
    sent = slide("s1", quiz("a", picture=picture), scene={"parts": [clip | {"text": ""}]})
    response = await teacher.change(sent)
    assert response.json()["files"].keys() == {picture, sound}
    assert all(url.startswith("/api/") for url in response.json()["files"].values())
    assert (await teacher.read())["files"].keys() == {picture, sound}
    assert await teacher.used() == {picture, sound}

    # Bản trước của slide và bộ slide trước vẫn giữ file, nhưng không gửi đường dẫn ra.
    def keep_old(lesson: Lesson) -> None:
        assert lesson.deck
        first, *rest = lesson.deck["slides"]
        old = {**first, "scene": None, "blocks": [{**first["blocks"][0], "files": [other]}]}
        lesson.deck = {**lesson.deck, "slides": [{**first, "previous": old}, *rest]}
        lesson.previous_deck = {"slides": [first], "source": ""}

    await teacher.edit_row(keep_old)
    assert (await teacher.saved(slide("s1", scene=None)))["has_previous"] is True
    assert await teacher.used() == {picture, sound, other}
    assert (await teacher.read())["files"] == {}


async def test_file_cua_nguoi_khac(teacher: Teacher, new_user: NewUser) -> None:
    theirs = await teacher.add_file((await new_user("khac@example.com")).id)
    for file in (theirs, str(uuid4())):
        refused = await teacher.change(slide("s1", quiz("a", picture=file)))
        assert (refused.status_code, refused.json()["details"]) == (422, {"files": [file]})
    assert (await teacher.read())["content_version"] == 1


# Dàn ý


def section(name: str, **more: Any) -> Json:
    base = {"id": name, "name": f"Phần {name}", "activity": "start", "minutes": 5}
    return base | {"goals": ["Hiểu bài"], "sources": [], "data": {}} | more


async def test_luu_dan_y(teacher: Teacher) -> None:
    async def put(rev: int | None, *sections: Json) -> httpx2.Response:
        body = {"rev": rev, "sections": sections}
        return await teacher.client.put(f"{teacher.path}/outline", json=body)

    first = (await put(None, section("p1"))).json()
    assert (first["content_version"], first["outline"]["rev"]) == (2, 2)
    assert first["outline_stale"] is False
    # Lưu slide không làm dàn ý đang sửa thành bản cũ.
    await teacher.saved(slide("s1", quiz("a"), section_id="p1"))
    source = stale.of_outline([Section.model_validate(section("p1"))])

    def compose(lesson: Lesson) -> None:
        lesson.deck = {**(lesson.deck or {}), "source": source}

    await teacher.edit_row(compose)
    assert (await teacher.read())["deck"]["stale"] is False

    second = await put(2, section("p2"), section("p1"))
    assert second.json()["outline"]["rev"] == 4
    assert (await teacher.read())["deck"]["stale"] is True
    refused = await put(2, section("p3"))
    assert (refused.status_code, refused.json()["code"]) == (409, "version_conflict")
    assert refused.json()["details"]["outline"] == second.json()["outline"]
    assert (await put(None, section("p3"))).status_code == 409
    assert fields(await put(4, section("p1"), section("p1")))[0][1] == "repeated_id"

    await teacher.edit_row(lambda lesson: setattr(lesson, "minutes", 45))
    assert (await teacher.read())["outline_stale"] is True
    # Sửa dàn ý cũ thì nó vẫn cũ.
    assert (await put(4, section("p1"))).json()["outline_stale"] is True


# Khóa phần AI đang làm


def kind(name: str, locks: Locks, slot: Slot = Slot.CONTENT) -> RunKind:
    return RunKind(
        name=name,
        slot=slot,
        lane=Lane.COMPOSE,
        price=Price(cost=0),
        time_limit=timedelta(seconds=1),
        input=fake.Input,
        work=fake.work,
        locks=lambda _: locks,
    )


KINDS = RunKinds(
    [
        kind("all", LOCK_ALL),
        kind("one", Locks(slides=frozenset({"s1"}))),
        kind("scenes", Locks(scenes=frozenset({"s1"}))),
        kind("free", LOCK_ALL, Slot.FREE),
    ]
)


@pytest.mark.parametrize(
    ("running", "blocked"),
    [
        ("all", {"edit", "scene", "other", "delete", "order", "outline"}),
        ("gone", {"edit", "scene", "other", "delete", "order", "outline"}),
        ("one", {"edit", "scene", "delete"}),
        ("scenes", {"scene"}),
        ("free", set()),
        (None, set()),
    ],
)
async def test_khoa_phan_ai_dang_lam(
    teacher: Teacher, running: str | None, blocked: set[str]
) -> None:
    teacher.app.state.run_kinds = KINDS
    if running:
        async with teacher.app.state.sessions.begin() as db:
            run = Run(
                user_id=teacher.user_id,
                lesson_id=teacher.lesson_id,
                kind=running,
                slot=Slot.FREE if running == "free" else Slot.CONTENT,
                request_id=uuid4(),
                input={},
                cost=0,
                status=RunStatus.QUEUED,
            )
            db.add(run)

    async def rev(name: str) -> int:
        return int((await teacher.slides())[name]["rev"])

    outline = {"rev": None, "sections": [section("p1")]}
    results = {
        "edit": await teacher.change(slide("s1", quiz("a"))),
        "scene": await teacher.change(slide("s1", quiz("a"), scene=None)),
        "other": await teacher.change(slide("s2", quiz("a"), scene=None)),
        "order": await teacher.patch(order=["s3", "s2", "s1"]),
        "outline": await teacher.client.put(f"{teacher.path}/outline", json=outline),
        "delete": await teacher.patch(deleted=[{"id": "s1", "rev": await rev("s1")}]),
    }
    codes = {name: response.status_code for name, response in results.items()}
    assert codes == {name: 409 if name in blocked else 200 for name in results}
    assert all(results[name].json()["code"] == "content_locked" for name in blocked)
