from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Row


class Lesson(Row):
    """Mới đủ cho lần chạy. Thẻ B1 thêm các cột còn lại."""

    __tablename__ = "lessons"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(server_default=text("''"))
    outline: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    deck: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Tăng mỗi lần dàn ý hay bộ slide đổi.
    content_version: Mapped[int] = mapped_column(server_default=text("0"))
