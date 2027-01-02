"""Kênh báo lần chạy vừa đổi: một kết nối nghe cho cả tiến trình, chia cho các trình duyệt."""

import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import psycopg
from sqlalchemy import make_url

from lecture_core.runs.service import CHANGED_CHANNEL

log = logging.getLogger(__name__)

RETRY_SECONDS = 2


class Watcher:
    """Một trình duyệt đang mở kênh của một bài."""

    def __init__(self) -> None:
        self._changed: set[UUID] = set()
        self._news = asyncio.Event()
        # Mất kết nối nghe thì có thể đã sót tin: đóng kênh để trình duyệt mở lại từ đầu.
        self.lost = False

    def tell(self, run_id: UUID) -> None:
        self._changed.add(run_id)
        self._news.set()

    def close(self) -> None:
        self.lost = True
        self._news.set()

    async def wait(self) -> set[UUID]:
        """Các lần chạy đã đổi từ lần hỏi trước. Đổi nhiều lần trong lúc bận thì gộp làm một."""
        await self._news.wait()
        self._news.clear()
        changed, self._changed = self._changed, set()
        return changed


class RunChannel:
    def __init__(self, database_url: str) -> None:
        url = make_url(database_url).set(drivername="postgresql")
        self._dsn = url.render_as_string(hide_password=False)
        self._watchers: dict[UUID, set[Watcher]] = {}
        self.listening = False

    @contextmanager
    def watch(self, lesson_id: UUID) -> Iterator[Watcher]:
        watcher = Watcher()
        if not self.listening:
            watcher.close()
        self._watchers.setdefault(lesson_id, set()).add(watcher)
        try:
            yield watcher
        finally:
            others = self._watchers[lesson_id]
            others.discard(watcher)
            if not others:
                del self._watchers[lesson_id]

    async def run(self) -> None:
        """Nghe mãi, mất kết nối thì nối lại."""
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(
                    self._dsn, autocommit=True, connect_timeout=5
                ) as db:
                    await db.execute(f"LISTEN {CHANGED_CHANNEL}")
                    self.listening = True
                    async for notice in db.notifies():
                        lesson_id, run_id = map(UUID, notice.payload.split())
                        for watcher in self._watchers.get(lesson_id, ()):
                            watcher.tell(run_id)
            except psycopg.Error as error:
                log.warning("Mất kênh tiến độ: %s", type(error).__name__)
            finally:
                self.listening = False
                for watchers in self._watchers.values():
                    for watcher in watchers:
                        watcher.close()
            await asyncio.sleep(RETRY_SECONDS)
