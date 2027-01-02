"""Worker: nhận việc từ bảng `runs` rồi chạy."""

import asyncio
import logging
import traceback
from collections.abc import Callable, Coroutine, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import psycopg
from lecture_contract import RunStopped, TemporaryError
from sqlalchemy import make_url, select
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lecture_core.ai.client import ModelClient
from lecture_core.ai.errors import CostLimit
from lecture_core.ai.gateway import Ai
from lecture_core.config import Settings
from lecture_core.credits.service import wrong_balances
from lecture_core.gpu.machine import Gpu, GpuOff
from lecture_core.runs import service
from lecture_core.runs.context import RunContext
from lecture_core.runs.kinds import RunKind, RunKinds, RunResult
from lecture_core.runs.models import Run, RunStatus

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Timing:
    """Các mốc ở spec/core/05, mục 4. Test rút ngắn lại."""

    poll: timedelta = timedelta(seconds=2)
    heartbeat: timedelta = timedelta(seconds=15)
    stale: timedelta = timedelta(minutes=2)
    retry_after: timedelta = timedelta(seconds=20)
    reap: timedelta = timedelta(seconds=30)
    audit: timedelta = timedelta(days=1)
    # Lúc tắt để nâng cấp, đợi việc đang chạy thêm bấy lâu.
    drain: timedelta = timedelta(seconds=60)


@dataclass(frozen=True)
class Job:
    """Việc định kỳ của worker."""

    every: timedelta
    run: Callable[[], Coroutine[Any, Any, object]]


def describe(error: BaseException) -> str:
    """Loại lỗi và chỗ lỗi. Không ghi lời lỗi, vì trong đó có thể có nội dung bài."""
    return f"{type(error).__name__}\n{''.join(traceback.format_tb(error.__traceback__))}"


def _mark_seen(task: asyncio.Task[Any]) -> None:
    """Lỗi không ai xem thì asyncio tự in cả lời lỗi ra nhật ký."""
    if not task.cancelled():
        task.exception()


class Worker:
    def __init__(
        self,
        settings: Settings,
        sessions: async_sessionmaker[AsyncSession],
        kinds: RunKinds,
        timing: Timing | None = None,
        jobs: Sequence[Job] = (),
    ) -> None:
        self._settings = settings
        self._sessions = sessions
        self._kinds = kinds
        self._timing = timing or Timing()
        self._jobs = jobs
        self._models = ModelClient(settings)
        self._gpu = Gpu(settings.vast_key) if settings.vast_key else None
        self._stopping = False
        self._news = asyncio.Event()

    async def run(self, stop: asyncio.Event) -> None:
        """Chạy tới khi `stop` được bật, rồi đợi việc đang làm và trả lại phần chưa xong."""
        slots = [
            asyncio.create_task(self._slot(names))
            for lane, size in self._settings.worker_slots.items()
            if (names := [kind.name for kind in self._kinds.values() if kind.lane == lane])
            for _ in range(size)
        ]
        helpers = [
            asyncio.create_task(self._listen()),
            asyncio.create_task(self._repeat(self._timing.reap, self.reap)),
            asyncio.create_task(self._repeat(self._timing.audit, self.audit)),
            *(asyncio.create_task(self._repeat(job.every, job.run)) for job in self._jobs),
        ]
        try:
            await stop.wait()
            self._stopping = True
            self._wake()
            if slots:
                await asyncio.wait(slots, timeout=self._timing.drain.total_seconds())
        finally:
            for task in slots + helpers:
                task.cancel()
            await asyncio.gather(*slots, *helpers, return_exceptions=True)
            await self._models.close()
            if self._gpu:
                await self._gpu.close()

    def _wake(self) -> None:
        self._news.set()
        self._news = asyncio.Event()

    async def _slot(self, kinds: list[str]) -> None:
        """Một chỗ làm việc: mỗi lúc một việc."""
        while not self._stopping:
            # Lấy trước khi hỏi bảng, để việc tới đúng lúc đang hỏi không bị bỏ lỡ.
            news = self._news
            try:
                async with self._sessions.begin() as db:
                    run = await service.claim(db, kinds)
                if run:
                    await self.execute(run)
                    continue
            except Exception as error:
                log.error("Không nhận được việc: %s", describe(error))
            with suppress(TimeoutError):
                await asyncio.wait_for(news.wait(), self._timing.poll.total_seconds())

    async def execute(self, run: Run) -> None:
        kind = self._kinds[run.kind]
        work = asyncio.create_task(self._work(kind, run))
        work.add_done_callback(_mark_seen)
        beat = asyncio.create_task(self._beat(run))
        try:
            limit = kind.time_limit.total_seconds()
            done, _ = await asyncio.wait(
                {work, beat}, timeout=limit, return_when=asyncio.FIRST_COMPLETED
            )
            if work in done:
                await self._settle(kind, run, work)
            elif beat in done:
                log.info("Lần chạy %s đã dừng", run.id)
            else:
                log.warning("Lần chạy %s (%s) quá giờ", run.id, run.kind)
                # Đóng trước rồi mới dừng code: tắt worker đúng lúc này thì việc không chạy lại.
                await self._fail(run, service.TOO_LONG, retry=False)
        except asyncio.CancelledError:
            await self._end_task(work)
            async with self._sessions.begin() as db:
                await service.give_back(db, run.id, run.lease)
            raise
        finally:
            await self._end_task(work)
            await self._end_task(beat)

    async def _work(self, kind: RunKind, run: Run) -> RunResult:
        data = kind.input.model_validate(run.input)
        ai = Ai(self._settings, self._models, self._sessions, run.id, self._gpu)
        context = RunContext(self._sessions, run.id, run.lease, run.lesson_id, data, ai)
        return await kind.work(context)

    async def _settle(self, kind: RunKind, run: Run, work: asyncio.Task[RunResult]) -> None:
        try:
            async with self._sessions.begin() as db:
                await service.finish(db, kind, run.id, run.lease, work.result())
        except RunStopped:
            log.info("Lần chạy %s đã dừng", run.id)
        except (TemporaryError, OperationalError, InterfaceError) as error:
            log.warning("Lần chạy %s (%s) lỗi tạm thời: %s", run.id, run.kind, describe(error))
            await self._fail(run, service.CRASHED, retry=True)
        except CostLimit:
            await self._fail(run, service.TOO_COSTLY, retry=False)
        except GpuOff:
            await self._fail(run, service.SERVICE_OFF, retry=False)
        except (Exception, asyncio.CancelledError) as error:
            if isinstance(error, asyncio.CancelledError) and not work.cancelled():
                raise  # worker đang tắt, không phải việc tự hủy
            log.error("Lần chạy %s (%s) lỗi: %s", run.id, run.kind, describe(error))
            await self._fail(run, service.CRASHED, retry=False)

    async def _fail(self, run: Run, failure: service.Failure, *, retry: bool) -> None:
        async with self._sessions.begin() as db:
            after = self._timing.retry_after if retry else None
            await service.fail(db, run.id, run.lease, failure, retry_after=after)

    async def _beat(self, run: Run) -> None:
        """Kết thúc khi lần chạy không còn là của worker này."""
        while True:
            await asyncio.sleep(self._timing.heartbeat.total_seconds())
            try:
                async with self._sessions.begin() as db:
                    if not await service.beat(db, run.id, run.lease):
                        return
            except Exception as error:
                log.warning("Không ghi được nhịp sống: %s", describe(error))

    @staticmethod
    async def _end_task(task: asyncio.Task[Any]) -> None:
        """Hủy và đợi dừng hẳn. Việc không chịu dừng thì bỏ lại; nó không còn ghi được gì."""
        if not task.done():
            task.cancel()
            await asyncio.wait({task}, timeout=10)

    async def _repeat(
        self, every: timedelta, job: Callable[[], Coroutine[Any, Any, object]]
    ) -> None:
        while True:
            try:
                await job()
            except Exception as error:
                log.error("Việc định kỳ lỗi: %s", describe(error))
            await asyncio.sleep(every.total_seconds())

    async def _listen(self) -> None:
        """Có việc mới thì báo ngay. Mất kết nối thì các chỗ vẫn tự hỏi bảng mỗi 2 giây."""
        url = make_url(self._settings.database_url).set(drivername="postgresql")
        dsn = url.render_as_string(hide_password=False)
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(dsn, autocommit=True) as db:
                    await db.execute(f"LISTEN {service.QUEUED_CHANNEL}")
                    async for _ in db.notifies():
                        self._wake()
            except psycopg.Error as error:
                log.warning("Mất kênh báo việc mới: %s", describe(error))
            await asyncio.sleep(self._timing.poll.total_seconds())

    async def reap(self) -> None:
        """Thu hồi việc của worker đã chết, và việc của package đã tắt."""
        stale = self._timing.stale
        async with self._sessions() as db:
            dead = (
                await db.execute(select(Run.id, Run.lease).where(service.is_stale(stale)))
            ).all()
            unknown = (
                await db.scalars(
                    select(Run.id).where(
                        Run.status == RunStatus.QUEUED, Run.kind.not_in(list(self._kinds))
                    )
                )
            ).all()
        for run_id, lease in dead:
            log.warning("Lần chạy %s mất nhịp sống", run_id)
            async with self._sessions.begin() as db:
                await service.fail(
                    db,
                    run_id,
                    lease,
                    service.CRASHED,
                    retry_after=self._timing.retry_after,
                    stale_after=stale,
                )
        for run_id in unknown:
            async with self._sessions.begin() as db:
                await service.drop_unknown(db, run_id)

    async def audit(self) -> None:
        # Thẻ F2 đưa lỗi này lên trang quản trị.
        async with self._sessions() as db:
            for user_id, balance, booked in await wrong_balances(db):
                log.error("Sổ credit lệch: %s có %s, sổ ghi %s", user_id, balance, booked)
