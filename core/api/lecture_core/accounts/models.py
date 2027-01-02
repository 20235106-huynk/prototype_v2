from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, LargeBinary, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from lecture_core.db import Base, Row


class Role(StrEnum):
    TEACHER = "teacher"
    ADMIN = "admin"


class User(Row):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("credit_balance >= 0", "credit_not_negative"),
        CheckConstraint("role IN ('teacher', 'admin')", "role"),
        CheckConstraint("email = lower(email)", "email_lower"),
    )

    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(server_default=Role.TEACHER)
    is_locked: Mapped[bool] = mapped_column(server_default=text("false"))
    # Chỉ hàm credit của core được đổi số này (spec/core/05, mục 6).
    credit_balance: Mapped[int] = mapped_column(server_default=text("0"))


class LoginSession(Base):
    """Một lần đăng nhập. Chỉ giữ mã băm, nên lộ bảng này không vào được tài khoản."""

    __tablename__ = "sessions"

    token_hash: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class LoginAttempt(Row):
    """Một lần nhập sai mật khẩu. Email có thể không thuộc tài khoản nào."""

    __tablename__ = "login_attempts"
    __table_args__ = (
        Index(None, "email", "created_at"),
        Index(None, "network", "created_at"),
        Index(None, "created_at"),
    )

    email: Mapped[str] = mapped_column(String(254))
    network: Mapped[str]
