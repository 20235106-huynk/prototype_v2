from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Base, Row


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE = (RunStatus.QUEUED, RunStatus.RUNNING)


class Slot(StrEnum):
    """Việc nào không được chạy cùng lúc với việc nào trên cùng một bài."""

    CONTENT = "content"  # ghi dàn ý, slide hoặc cảnh: mỗi lúc một việc
    VIDEO = "video"  # mỗi lúc một việc, chạy cùng việc khác được
    SUPPLY = "supply"  # xử lý học liệu: nhiều việc cùng lúc, nhưng không cùng CONTENT
    FREE = "free"  # không vướng việc nào


class Run(Row):
    """Một lần chạy. Bảng này cũng là hàng đợi.

    Thẻ đọc tài liệu sẽ thêm lần chạy gắn với tài liệu.
    """

    __tablename__ = "runs"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id"),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')", "status"
        ),
        CheckConstraint("refunded BETWEEN 0 AND cost", "refunded"),
        Index(
            "uq_runs_one_active",
            "lesson_id",
            "slot",
            unique=True,
            postgresql_where=text(
                "status IN ('queued', 'running') AND slot IN ('content', 'video')"
            ),
        ),
        Index("ix_runs_queue", "run_after", postgresql_where=text("status = 'queued'")),
        Index("ix_runs_running", "heartbeat_at", postgresql_where=text("status = 'running'")),
        Index(None, "lesson_id", "created_at"),
        Index(None, "user_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    lesson_id: Mapped[UUID] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"))
    kind: Mapped[str]
    slot: Mapped[str]
    request_id: Mapped[UUID]
    input: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(server_default=RunStatus.QUEUED)
    progress: Mapped[int] = mapped_column(server_default=text("0"))
    message: Mapped[str] = mapped_column(server_default=text("''"))
    cost: Mapped[int]
    refunded: Mapped[int] = mapped_column(server_default=text("0"))
    error_code: Mapped[str | None]
    error_message: Mapped[str | None]
    finished_at: Mapped[datetime | None]

    # Tăng mỗi lần có worker nhận việc, không bao giờ giảm. Worker cũ không khớp số này nên
    # không ghi được gì.
    lease: Mapped[int] = mapped_column(server_default=text("0"))
    # Chỉ tăng khi lỗi tạm thời hoặc mất nhịp sống.
    retries: Mapped[int] = mapped_column(server_default=text("0"))
    run_after: Mapped[datetime] = mapped_column(server_default=func.now())
    heartbeat_at: Mapped[datetime | None]


class RunPart(Base):
    """Kết quả một phần việc tốn tiền. Lượt thử sau dùng lại, không làm lại."""

    __tablename__ = "run_parts"

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(primary_key=True)
    result: Mapped[Any] = mapped_column(JSONB)
