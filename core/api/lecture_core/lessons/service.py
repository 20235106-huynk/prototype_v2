"""Lưu dàn ý và bộ slide (spec/core/04, mục 9; 08, mục 3).

Mọi hàm chạy trong giao dịch của nơi gọi, và không tự commit.
"""

from collections import Counter
from collections.abc import Collection
from typing import Any, NoReturn
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.config import Settings
from lecture_core.errors import ApiError
from lecture_core.files.service import set_refs
from lecture_core.lessons import stale
from lecture_core.lessons.blocks import Blocks, Problem
from lecture_core.lessons.content import Id, Outline, Section
from lecture_core.lessons.models import Lesson, lock_own_lesson
from lecture_core.lessons.slides import (
    BadSlide,
    OpenSlide,
    Rules,
    SlideInput,
    build_slide,
    deck_files,
    open_slide,
)
from lecture_core.runs.kinds import LOCK_ALL, Locks, RunKinds
from lecture_core.runs.models import ACTIVE, Run, Slot

# Tên trong `file_refs`.
HOLDER = "lesson"

type Stored = dict[str, Any]


class ChangedSlide(BaseModel):
    # `rev` của bản mà giáo viên đang sửa.
    rev: int
    slide: SlideInput


class AddedSlide(BaseModel):
    # None: đặt lên đầu. Chỉ được vào slide thêm trước đó trong cùng yêu cầu cũng được.
    after: Id | None
    slide: SlideInput


class DeletedSlide(BaseModel):
    id: Id
    rev: int


class DeckChange(BaseModel):
    changed: list[ChangedSlide] = []
    added: list[AddedSlide] = []
    deleted: list[DeletedSlide] = []
    # Đủ các mã sau khi thêm và xóa. None: giữ thứ tự.
    order: list[Id] | None = None


class OutlineChange(BaseModel):
    # None: bài chưa có dàn ý.
    rev: int | None
    sections: list[Section] = Field(min_length=1, max_length=30)


class DeckConflict(Exception):
    """Trình duyệt đang giữ bản cũ. Nơi gọi trả kèm bản mới của các slide này."""

    def __init__(self, slide_ids: Collection[str] = ()) -> None:
        super().__init__("bản cũ")
        self.slide_ids = slide_ids


def _invalid(problems: list[Problem], message: str = "") -> NoReturn:
    message = message or "Có chỗ trên slide chưa đúng nên chưa lưu được. Bạn xem lại chỗ vừa sửa."
    raise ApiError(422, "invalid_input", message, {"fields": problems})


def _locked(slide_ids: Collection[str] = ()) -> NoReturn:
    message = "AI đang làm phần này. Bạn đợi xong rồi sửa tiếp."
    raise ApiError(409, "content_locked", message, {"slides": sorted(slide_ids)})


async def _active_locks(db: AsyncSession, lesson_id: UUID, kinds: RunKinds) -> Locks:
    """Mỗi bài có nhiều nhất một việc đang ghi nội dung."""
    run = await db.scalar(
        select(Run).where(
            Run.lesson_id == lesson_id, Run.status.in_(ACTIVE), Run.slot == Slot.CONTENT
        )
    )
    if run is None:
        return Locks()
    kind = kinds.get(run.kind)
    return kind.locks(kind.input.model_validate(run.input)) if kind else LOCK_ALL


async def write_deck(db: AsyncSession, lesson: Lesson, deck: Stored) -> None:
    """Ghi bộ slide và các file nó dùng. Nơi gọi đang khóa bài và tự tăng `content_version`."""
    lesson.deck = deck
    await db.flush()
    used = deck_files([lesson.deck, lesson.previous_deck])
    await set_refs(db, lesson.user_id, HOLDER, lesson.id, used)


async def save_outline(
    db: AsyncSession, user_id: UUID, lesson_id: UUID, change: OutlineChange, kinds: RunKinds
) -> Lesson:
    lesson = await lock_own_lesson(db, user_id, lesson_id)
    if (await _active_locks(db, lesson_id, kinds)).everything:
        _locked()
    old = Outline.model_validate(lesson.outline) if lesson.outline else None
    if change.rev != (old.rev if old else None):
        message = "Dàn ý vừa được sửa ở nơi khác. Bạn xem bản mới rồi sửa lại."
        raise ApiError(409, "version_conflict", message, {"outline": lesson.outline})
    if len({section.id for section in change.sections}) != len(change.sections):
        message = "Dàn ý có hai phần trùng mã. Bạn tải lại trang rồi sửa lại."
        _invalid([{"at": ["body", "sections"], "type": "repeated_id"}], message)
    lesson.content_version += 1
    # Sửa dàn ý không có nghĩa là nó đã khớp với thông tin bài, nên giữ dấu cũ.
    source = old.source if old else stale.of_info(lesson)
    outline = Outline(sections=change.sections, rev=lesson.content_version, source=source)
    lesson.outline = outline.model_dump(mode="json")
    await db.flush()
    return lesson


async def save_deck(
    db: AsyncSession,
    user_id: UUID,
    lesson_id: UUID,
    change: DeckChange,
    *,
    blocks: Blocks,
    kinds: RunKinds,
    settings: Settings,
) -> tuple[Lesson, list[OpenSlide]]:
    """Lưu hết hoặc không lưu gì. Trả bài và các slide vừa sửa hoặc thêm."""
    lesson = await lock_own_lesson(db, user_id, lesson_id)
    if lesson.deck is None:
        raise ApiError(409, "not_ready", "Bài chưa có slide.")
    edited = [item.slide.id for item in change.changed]
    added = [item.slide.id for item in change.added]
    deleted = [item.id for item in change.deleted]
    if repeated := [key for key, times in Counter(edited + added + deleted).items() if times > 1]:
        _invalid([{"at": ["body"], "type": "repeated_id", "ids": repeated}])

    locks = await _active_locks(db, lesson_id, kinds)
    with_scene = {
        item.slide.id for item in change.changed if "scene" in item.slide.model_fields_set
    }
    busy = {*edited, *deleted} & locks.slides | with_scene & locks.scenes
    if locks.everything or busy:
        _locked(busy)

    stored: dict[str, Stored] = {slide["id"]: slide for slide in lesson.deck["slides"]}
    held = [(item.slide.id, item.rev) for item in change.changed]
    held += [(item.id, item.rev) for item in change.deleted]
    old = [key for key, rev in held if key not in stored or stored[key]["rev"] != rev]
    if old := old + [key for key in added if key in stored]:
        raise DeckConflict(old)
    if not held and not added and change.order in (None, list(stored)):
        return lesson, []

    lesson.content_version += 1
    saved = _build(lesson, change, stored, blocks, settings)
    order = _new_order(list(stored), change)
    if len(order) > settings.max_slides:
        message = f"Mỗi bài có nhiều nhất {settings.max_slides} slide."
        problem = {"at": ["body", "added"], "type": "too_many_slides", "limit": settings.max_slides}
        _invalid([problem], message)
    slides = stored | {item.slide.id: item.slide.model_dump(mode="json") for item in saved}
    await write_deck(db, lesson, {**lesson.deck, "slides": [slides[key] for key in order]})
    return lesson, saved


def _build(
    lesson: Lesson,
    change: DeckChange,
    stored: dict[str, Stored],
    blocks: Blocks,
    settings: Settings,
) -> list[OpenSlide]:
    """Kiểm hết mọi slide rồi mới báo, để giáo viên thấy đủ các chỗ sai một lần."""
    rules = Rules(
        max_blocks=settings.max_blocks,
        max_steps=settings.max_steps,
        sections=frozenset(section["id"] for section in (lesson.outline or {}).get("sections", ())),
        speakers=frozenset(speaker["id"] for speaker in lesson.speakers),
    )
    problems: list[Problem] = []
    saved = []
    sent = [("changed", index, item.slide) for index, item in enumerate(change.changed)]
    sent += [("added", index, item.slide) for index, item in enumerate(change.added)]
    for where, index, slide in sent:
        old = open_slide(blocks, stored[slide.id]) if where == "changed" else None
        try:
            saved.append(build_slide(blocks, rules, slide, old, lesson.content_version))
        except BadSlide as error:
            at = ["body", where, index, "slide"]
            problems += [{**item, "at": [*at, *item["at"]]} for item in error.problems]
    if problems:
        _invalid(problems)
    return saved


def _new_order(order: list[str], change: DeckChange) -> list[str]:
    for deleted in change.deleted:
        order.remove(deleted.id)
    for item in change.added:
        if item.after is not None and item.after not in order:
            raise DeckConflict
        order.insert(0 if item.after is None else order.index(item.after) + 1, item.slide.id)
    if change.order is None:
        return order
    if Counter(change.order) != Counter(order):
        raise DeckConflict
    return change.order
