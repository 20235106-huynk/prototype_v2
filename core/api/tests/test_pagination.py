from datetime import UTC, datetime

import pytest
from lecture_core.accounts.models import User
from lecture_core.errors import ApiError
from lecture_core.pagination import fetch_page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.anyio


async def test_khong_sot_khong_lap_khi_trung_gio(db: AsyncSession) -> None:
    at = datetime(2027, 1, 2, tzinfo=UTC)
    db.add_all(
        User(email=f"{i}@example.com", name="", password_hash="", created_at=at) for i in range(7)
    )
    await db.commit()
    seen: list[str] = []
    sizes = []
    cursor = None
    while True:
        rows, cursor = await fetch_page(db, select(User), User, cursor, 3)
        seen += [user.email for user in rows]
        sizes.append(len(rows))
        if cursor is None:
            break
    assert sizes == [3, 3, 1]
    assert len(set(seen)) == 7


@pytest.mark.parametrize("cursor", ["sai", "e30=", "WzEsIDJd", "é", "WyIyMDI3LTAxLTAyIiwgIngiXQ=="])
async def test_cursor_hong(db: AsyncSession, cursor: str) -> None:
    with pytest.raises(ApiError, match="invalid_input"):
        await fetch_page(db, select(User), User, cursor, 3)
