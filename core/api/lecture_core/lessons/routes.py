from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from lecture_core.accounts.routes import CurrentUser
from lecture_core.db import Db
from lecture_core.errors import not_found
from lecture_core.lessons.models import Lesson

router = APIRouter(tags=["lessons"])


async def _own_lesson(lesson_id: UUID, db: Db, user: CurrentUser) -> Lesson:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.user_id != user.id:
        raise not_found()
    return lesson


OwnLesson = Annotated[Lesson, Depends(_own_lesson)]


class LessonView(BaseModel):
    """Mới đủ cho khung màn hình. Thẻ B1 thêm phần còn lại."""

    id: UUID
    title: str
    content_version: int
    has_slides: bool


@router.get("/lessons/{lesson_id}")
async def get_lesson(lesson: OwnLesson) -> LessonView:
    return LessonView(
        id=lesson.id,
        title=lesson.title,
        content_version=lesson.content_version,
        has_slides=lesson.deck is not None,
    )
