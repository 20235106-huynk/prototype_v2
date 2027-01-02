"""Bài giảng (spec/core/04)."""

from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Row
from lecture_core.errors import not_found
from lecture_core.materials.models import Material


class Lesson(Row):
    """Thẻ C1 thêm khoảng trang."""

    __tablename__ = "lessons"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(server_default=text("''"))
    material_id: Mapped[UUID | None] = mapped_column(ForeignKey(Material.id), index=True)
    # Bài nháp có thể chưa chọn môn.
    package: Mapped[str | None]
    package_version: Mapped[str | None]
    lesson_type: Mapped[str | None]
    # Giá trị các tùy chọn mà package khai trong bản khai.
    options: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    grade: Mapped[str] = mapped_column(server_default=text("''"))
    minutes: Mapped[int | None]
    # Người nói ngoài người giảng: danh sách `content.Speaker`.
    speakers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'"))
    # Một `content.Outline`.
    outline: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Một `content.Deck`. Chỉ ghi qua `service.write_deck`, để không sót file đang dùng.
    deck: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Bộ slide ngay trước lần AI soạn lại cả bộ.
    previous_deck: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Tăng mỗi lần dàn ý hay bộ slide đổi.
    content_version: Mapped[int] = mapped_column(server_default=text("0"))


async def lock_own_lesson(db: AsyncSession, user_id: UUID, lesson_id: UUID) -> Lesson:
    """Khóa bài và đọc bản mới nhất. Mọi chỗ ghi vào bài đều bắt đầu từ đây."""
    lesson = await db.scalar(
        select(Lesson)
        .where(Lesson.id == lesson_id, Lesson.user_id == user_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if lesson is None:
        raise not_found()
    return lesson
