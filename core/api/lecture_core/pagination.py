"""Phân trang bằng `cursor`, mới nhất trước (spec/core/08, mục 1)."""

import base64
import json
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.db import Row
from lecture_core.errors import ApiError

MAX_ITEMS = 50

Limit = Annotated[int, Query(ge=1, le=MAX_ITEMS)]


class Page[Item](BaseModel):
    items: list[Item]
    # Gửi lại ở `?cursor=` để lấy trang sau; không có nghĩa là đã hết.
    next_cursor: str | None


def _encode(row: Row) -> str:
    return base64.urlsafe_b64encode(
        json.dumps([row.created_at.isoformat(), str(row.id)]).encode()
    ).decode()


def _decode(cursor: str) -> tuple[datetime, UUID]:
    try:
        at, row_id = json.loads(base64.urlsafe_b64decode(cursor))
        when = datetime.fromisoformat(at)
        if when.tzinfo is None:
            raise ValueError("thiếu múi giờ")
        return when, UUID(row_id)
    except (ValueError, TypeError, AttributeError):
        details = {"fields": [{"at": ["query", "cursor"], "type": "cursor"}]}
        raise ApiError(422, "invalid_input", "Trang này không còn đúng.", details) from None


async def fetch_page[R: Row](
    db: AsyncSession, query: Select[R], table: type[R], cursor: str | None, limit: int
) -> tuple[list[R], str | None]:
    """So cả giờ lẫn mã nên các dòng tạo cùng lúc không bị sót hay lặp."""
    key: Any = tuple_(table.created_at, table.id)
    if cursor:
        query = query.where(key < _decode(cursor))
    query = query.order_by(table.created_at.desc(), table.id.desc()).limit(limit + 1)
    rows = list(await db.scalars(query))
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, _encode(rows[-1]) if more else None
