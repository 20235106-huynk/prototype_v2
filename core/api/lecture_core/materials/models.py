"""Tài liệu của giáo viên (spec/core/04, mục 2)."""

from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Row


class Material(Row):
    """Thẻ C1 thêm file gốc, trang và hình."""

    __tablename__ = "materials"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str]
    # Danh sách `sections.Passage`.
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
