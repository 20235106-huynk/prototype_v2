"""Kết nối PostgreSQL và lớp gốc của các bảng."""

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, Request
from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Ràng buộc có tên cố định thì migration mới sửa hay xóa được.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012


class Row(Base):
    """Cột mọi bảng đều có."""

    __abstract__ = True

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def create_engine(url: str, idle_seconds: float = 60) -> AsyncEngine:
    """`idle_seconds`: một tiến trình bị treo giữa giao dịch thì PostgreSQL tự ngắt nó sau bấy lâu.

    Không có giới hạn này, tiến trình treo giữ khóa mãi và worker khác không thu hồi được việc.
    """
    options = f"-c idle_in_transaction_session_timeout={int(idle_seconds * 1000)}"
    return create_async_engine(
        url, pool_pre_ping=True, connect_args={"connect_timeout": 5, "options": options}
    )


def create_sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # Đọc lại sau commit sẽ gọi cơ sở dữ liệu ngầm, mà bản async không cho phép.
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Mỗi yêu cầu một phiên. Chỗ nào ghi thì tự gọi commit; quên thì không có gì được lưu."""
    async with request.app.state.sessions() as db:
        yield db


Db = Annotated[AsyncSession, Depends(get_db)]
