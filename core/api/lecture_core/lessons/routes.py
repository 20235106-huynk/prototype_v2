from collections.abc import Collection, Iterable, Mapping
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from lecture_contract import Data, Step
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from lecture_core.accounts.routes import CurrentUser
from lecture_core.config import Settings
from lecture_core.db import Db
from lecture_core.errors import ApiError, not_found
from lecture_core.files.models import File
from lecture_core.files.routes import Files
from lecture_core.files.storage import Storage
from lecture_core.lessons import service, stale
from lecture_core.lessons.blocks import Blocks
from lecture_core.lessons.content import Layout, Outline, Scene, Speaker
from lecture_core.lessons.models import Lesson
from lecture_core.lessons.slides import OpenSlide, open_slide, slide_files
from lecture_core.materials.models import Material
from lecture_core.materials.routes import MaterialView, Name
from lecture_core.packages.registry import Packages
from lecture_core.pagination import MAX_ITEMS, Limit, Page, fetch_page
from lecture_core.runs.kinds import RunKinds, get_kinds

router = APIRouter(tags=["lessons"])


async def _own_lesson(lesson_id: UUID, db: Db, user: CurrentUser) -> Lesson:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.user_id != user.id:
        raise not_found()
    return lesson


OwnLesson = Annotated[Lesson, Depends(_own_lesson)]


def get_blocks(request: Request) -> Blocks:
    blocks: Blocks = request.app.state.blocks
    return blocks


def _get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


AllBlocks = Annotated[Blocks, Depends(get_blocks)]
Kinds = Annotated[RunKinds, Depends(get_kinds)]


class NewLesson(Data):
    material_id: UUID
    package: str
    lesson_type: str
    title: Name
    grade: str = Field(max_length=50)
    minutes: int = Field(ge=5, le=300)


class LessonItem(Data):
    """Một dòng trong danh sách bài."""

    id: UUID
    title: str
    grade: str
    created_at: datetime

    @classmethod
    def of(cls, lesson: Lesson) -> "LessonItem":
        return cls(
            id=lesson.id, title=lesson.title, grade=lesson.grade, created_at=lesson.created_at
        )


class BlockView(Data):
    id: str
    type: str
    v: int
    zone: str
    data: dict[str, Any]
    text: str
    # False: thiếu package hoặc dữ liệu hỏng, chỉ hiện được `text` và không sửa được.
    readable: bool


class SlideView(Data):
    id: str
    rev: int
    section_id: str | None
    title: str
    layout: Layout
    blocks: list[BlockView]
    # Mã là `<khối>.<bước>`, theo đúng thứ tự bấm.
    steps: list[Step]
    notes: str
    scene: Scene | None
    # Chữ hoặc số bước đã đổi từ lúc viết cảnh.
    scene_stale: bool
    trust: str
    hidden_in_video: bool
    has_previous: bool

    @classmethod
    def of(cls, opened: OpenSlide) -> "SlideView":
        slide = opened.slide
        return cls(
            id=slide.id,
            rev=slide.rev,
            section_id=slide.section_id,
            title=slide.title,
            layout=slide.layout,
            blocks=[
                BlockView(
                    id=block.id,
                    type=block.type,
                    v=block.v,
                    zone=block.zone,
                    data=block.data,
                    text=block.text,
                    readable=block.id not in opened.unreadable,
                )
                for block in slide.blocks
            ],
            steps=slide.steps(),
            notes=slide.notes,
            scene=slide.scene,
            scene_stale=opened.scene_is_stale,
            trust=slide.trust,
            hidden_in_video=slide.hidden_in_video,
            has_previous=slide.previous is not None,
        )


class DeckView(Data):
    slides: list[SlideView]
    # Dàn ý đã đổi từ lúc soạn.
    stale: bool


class LessonView(Data):
    id: UUID
    title: str
    material: MaterialView | None
    package: str | None
    lesson_type: str | None
    options: dict[str, Any]
    grade: str
    minutes: int | None
    speakers: list[Speaker]
    content_version: int
    outline: Outline | None
    # Thông tin bài đã đổi từ lúc lập dàn ý.
    outline_stale: bool
    deck: DeckView | None
    # Đường dẫn có hạn của mọi file trên slide, theo mã. Hết hạn thì gọi GET /files/{id}.
    files: dict[UUID, str]


class SavedDeck(Data):
    content_version: int
    # Các slide vừa sửa hoặc thêm, kèm phần máy chủ tính.
    slides: list[SlideView]
    files: dict[UUID, str]


class SavedOutline(Data):
    content_version: int
    outline: Outline
    outline_stale: bool


async def _urls(
    db: AsyncSession, storage: Storage, slides: Iterable[Mapping[str, Any]]
) -> dict[UUID, str]:
    wanted = {file for slide in slides for file in slide_files({**slide, "previous": None})}
    if not wanted:
        return {}
    files = await db.scalars(select(File).where(File.id.in_(wanted)))
    return {file.id: storage.url(file.key, file.media_type) for file in files}


def _outline(lesson: Lesson) -> tuple[Outline | None, bool]:
    if lesson.outline is None:
        return None, False
    outline = Outline.model_validate(lesson.outline)
    return outline, outline.source != stale.of_info(lesson)


@router.post("/lessons", status_code=201)
async def create_lesson(body: NewLesson, request: Request, db: Db, user: CurrentUser) -> LessonItem:
    """Thẻ C3 thêm tùy chọn của package; tới lúc đó bài mới nhận giá trị mặc định."""
    packages: Packages = request.app.state.packages
    package = packages.on.get(body.package)
    wrong = None
    if package is None:
        wrong = "package"
    elif body.lesson_type not in {item.id for item in package.manifest.lesson_types}:
        wrong = "lesson_type"
    if package is None or wrong:
        message = "Môn hoặc loại tiết này không dùng được nữa. Bạn tải lại trang rồi chọn lại."
        details = {"fields": [{"at": ["body", wrong], "type": "unknown"}]}
        raise ApiError(422, "invalid_input", message, details)
    material = await db.get(Material, body.material_id)
    if material is None or material.user_id != user.id:
        raise not_found()
    lesson = Lesson(
        id=uuid4(),
        user_id=user.id,
        package_version=package.manifest.version,
        options={option.id: option.default for option in package.manifest.options},
        **body.model_dump(),
    )
    db.add(lesson)
    await db.commit()
    await db.refresh(lesson, ["created_at"])
    return LessonItem.of(lesson)


@router.get("/lessons")
async def list_lessons(
    db: Db, user: CurrentUser, cursor: str | None = None, limit: Limit = MAX_ITEMS
) -> Page[LessonItem]:
    mine = select(Lesson).where(Lesson.user_id == user.id)
    # Không đọc các cột nội dung, vì một bộ slide có thể nặng cả MB.
    light = load_only(Lesson.title, Lesson.grade, Lesson.created_at)
    lessons, following = await fetch_page(db, mine.options(light), Lesson, cursor, limit)
    return Page(items=[LessonItem.of(lesson) for lesson in lessons], next_cursor=following)


@router.get("/lessons/{lesson_id}")
async def get_lesson(lesson: OwnLesson, db: Db, blocks: AllBlocks, storage: Files) -> LessonView:
    material = await db.get(Material, lesson.material_id) if lesson.material_id else None
    outline, outline_stale = _outline(lesson)
    deck, files = None, {}
    if lesson.deck is not None:
        slides = [SlideView.of(open_slide(blocks, slide)) for slide in lesson.deck["slides"]]
        source = stale.of_outline(outline.sections) if outline else ""
        deck = DeckView(slides=slides, stale=lesson.deck["source"] != source)
        files = await _urls(db, storage, lesson.deck["slides"])
    return LessonView(
        id=lesson.id,
        title=lesson.title,
        material=MaterialView.of(material) if material else None,
        package=lesson.package,
        lesson_type=lesson.lesson_type,
        options=lesson.options,
        grade=lesson.grade,
        minutes=lesson.minutes,
        speakers=[Speaker.model_validate(speaker) for speaker in lesson.speakers],
        content_version=lesson.content_version,
        outline=outline,
        outline_stale=outline_stale,
        deck=deck,
        files=files,
    )


@router.put("/lessons/{lesson_id}/outline")
async def save_outline(
    lesson_id: UUID, body: service.OutlineChange, db: Db, user: CurrentUser, kinds: Kinds
) -> SavedOutline:
    lesson = await service.save_outline(db, user.id, lesson_id, body, kinds)
    await db.commit()
    outline, outline_stale = _outline(lesson)
    assert outline
    return SavedOutline(
        content_version=lesson.content_version, outline=outline, outline_stale=outline_stale
    )


@router.patch("/lessons/{lesson_id}/deck")
async def save_deck(
    lesson_id: UUID,
    body: service.DeckChange,
    db: Db,
    user: CurrentUser,
    blocks: AllBlocks,
    kinds: Kinds,
    storage: Files,
    settings: Annotated[Settings, Depends(_get_settings)],
) -> SavedDeck:
    try:
        lesson, saved = await service.save_deck(
            db, user.id, lesson_id, body, blocks=blocks, kinds=kinds, settings=settings
        )
    except service.DeckConflict as conflict:
        await db.rollback()
        raise await _conflict(db, storage, blocks, lesson_id, conflict.slide_ids) from None
    await db.commit()
    return SavedDeck(
        content_version=lesson.content_version,
        slides=[SlideView.of(slide) for slide in saved],
        files=await _urls(db, storage, [slide.slide.model_dump(mode="json") for slide in saved]),
    )


async def _conflict(
    db: AsyncSession, storage: Storage, blocks: Blocks, lesson_id: UUID, slide_ids: Collection[str]
) -> ApiError:
    """Kèm bản mới của các slide bị trùng (null là đã bị xóa), và thứ tự hiện tại."""
    deck = await db.scalar(select(Lesson.deck).where(Lesson.id == lesson_id)) or {"slides": []}
    now = {slide["id"]: slide for slide in deck["slides"]}
    newer = {key: now.get(key) for key in slide_ids}
    found = [slide for slide in newer.values() if slide]
    details = {
        "slides": [
            {
                "id": key,
                "slide": slide and SlideView.of(open_slide(blocks, slide)).model_dump(mode="json"),
            }
            for key, slide in newer.items()
        ],
        "files": {str(key): url for key, url in (await _urls(db, storage, found)).items()},
        "order": list(now),
    }
    message = "Slide vừa được sửa ở nơi khác nên chưa lưu được. Bạn xem bản mới rồi sửa lại."
    return ApiError(409, "version_conflict", message, details)
