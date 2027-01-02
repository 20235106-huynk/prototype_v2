from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Base, Row


class File(Row):
    __tablename__ = "files"
    __table_args__ = (
        Index("ix_files_unused", "unused_since", postgresql_where=text("unused_since IS NOT NULL")),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    # Khóa trong kho. Không đưa ra ngoài; trình duyệt chỉ nhận đường dẫn có hạn.
    key: Mapped[str] = mapped_column(unique=True)
    media_type: Mapped[str]
    size: Mapped[int]
    sha256: Mapped[str]
    # Từ lúc nào không còn ai dùng. File vừa tải lên cũng tính là chưa ai dùng.
    unused_since: Mapped[datetime | None] = mapped_column(server_default=func.now())


class FileRef(Base):
    """Một chỗ đang dùng file, ví dụ một bài hay một tài liệu."""

    __tablename__ = "file_refs"

    file_id: Mapped[UUID] = mapped_column(ForeignKey("files.id"), primary_key=True)
    holder: Mapped[str] = mapped_column(primary_key=True)
    holder_id: Mapped[UUID] = mapped_column(primary_key=True)

    __table_args__ = (Index(None, "holder", "holder_id"),)
