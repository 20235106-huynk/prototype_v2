from datetime import date
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Row


class EntryKind(StrEnum):
    CHARGE = "charge"
    REFUND = "refund"
    GRANT = "grant"


class CreditEntry(Row):
    """Một lần đổi số dư. Chỉ ghi thêm, không sửa, không xóa."""

    __tablename__ = "credit_entries"
    __table_args__ = (
        # Mỗi lần chạy có tối đa một dòng trừ và một dòng hoàn.
        UniqueConstraint("run_id", "kind"),
        CheckConstraint(
            "(kind = 'charge' AND amount < 0) OR (kind = 'refund' AND amount > 0)"
            " OR (kind = 'grant' AND amount <> 0)",
            "amount_sign",
        ),
        CheckConstraint("(kind = 'grant') = (run_id IS NULL)", "run_or_grant"),
        Index(None, "user_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str]
    amount: Mapped[int]
    balance_after: Mapped[int]
    # Chỉ là mã, không phải khóa ngoại: xóa bài không đụng tới sổ.
    run_id: Mapped[UUID | None]
    granted_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str | None]


class QuotaUse(Row):
    """Một lượt miễn phí đã dùng. Hoàn lượt là xóa dòng."""

    __tablename__ = "quota_uses"
    __table_args__ = (Index(None, "user_id", "kind", "day"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str]
    # Ngày theo giờ Việt Nam.
    day: Mapped[date]
    run_id: Mapped[UUID] = mapped_column(unique=True)
