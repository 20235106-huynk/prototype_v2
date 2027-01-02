"""Công cụ đưa cho code làm việc của một lần chạy."""

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from lecture_contract import RunStopped
from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lecture_core.ai.gateway import Ai
from lecture_core.runs import service
from lecture_core.runs.models import RunPart


class RunContext:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        run_id: UUID,
        lease: int,
        lesson_id: UUID,
        data: BaseModel,
        ai: Ai,
    ) -> None:
        self._sessions = sessions
        self._lease = lease
        self.run_id = run_id
        self.lesson_id = lesson_id
        # Đầu vào đã kiểm, đúng kiểu `RunKind.input`.
        self.input: Any = data
        self.ai = ai

    def db(self) -> AsyncSession:
        """Phiên ngắn để đọc dữ liệu. Không giữ trong lúc gọi AI."""
        return self._sessions()

    async def progress(self, percent: int, message: str) -> None:
        """Gọi trước mỗi chặng tốn tiền: lần chạy đã bị dừng thì ném RunStopped tại đây."""
        async with self._sessions.begin() as db:
            mine = await service.set_progress(db, self.run_id, self._lease, percent, message)
        if not mine:
            raise RunStopped

    async def part(self, key: str, make: Callable[[], Awaitable[Any]]) -> Any:
        """Làm một phần tốn tiền rồi lưu lại. Lượt thử sau nhận kết quả cũ, không làm lại.

        `make` trả dữ liệu JSON, và kết quả ở mọi lượt đều là bản đã lưu.
        """
        async with self._sessions() as db:
            done = await db.get(RunPart, (self.run_id, key))
        if done:
            return done.result
        result = await make()
        async with self._sessions.begin() as db:
            # Ghi nhịp sống trước để khóa dòng: đã bị dừng thì không lưu nữa.
            if not await service.beat(db, self.run_id, self._lease):
                raise RunStopped
            row = insert(RunPart).values(run_id=self.run_id, key=key, result=result)
            await db.execute(row.on_conflict_do_nothing())
            return (await db.get_one(RunPart, (self.run_id, key))).result
