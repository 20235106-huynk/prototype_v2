"""Cơ sở dữ liệu mới và một tài khoản, cho bài thử trọn luồng ở core/testing/e2e."""

import asyncio

from lecture_core.accounts import service
from lecture_core.accounts.models import Role
from lecture_core.cli import migrate
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.db import create_engine, create_sessions

from tests.conftest import PASSWORD, URL, recreate_db


async def seed() -> None:
    engine = create_engine(URL.render_as_string(hide_password=False))
    async with create_sessions(engine)() as db:
        user = await service.create_user(db, "co.lan@example.com", "Cô Lan", PASSWORD, Role.TEACHER)
        await change_balance(db, user.id, EntryKind.GRANT, 100)
        await db.commit()
    await engine.dispose()


if __name__ == "__main__":
    recreate_db()
    migrate()
    asyncio.run(seed())
