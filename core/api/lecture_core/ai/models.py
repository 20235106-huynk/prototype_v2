from decimal import Decimal
from uuid import UUID

from sqlalchemy import Index, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Row


class AiCall(Row):
    """Một lần gọi model, kể cả lần hỏng. Không ghi nội dung gửi đi hay nhận về."""

    __tablename__ = "ai_calls"
    __table_args__ = (Index(None, "created_at"),)

    # Chỉ là mã, không phải khóa ngoại: xóa bài không được làm mất sổ tiền.
    run_id: Mapped[UUID] = mapped_column(index=True)
    role: Mapped[str]
    model: Mapped[str]
    # "ok" hoặc loại lỗi, xem `CallError.outcome`.
    outcome: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    milliseconds: Mapped[int]
    # USD. Trống khi nhà cung cấp không cho biết, ví dụ lúc hết giờ.
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
