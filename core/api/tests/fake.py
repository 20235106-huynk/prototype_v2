"""Loại việc giả, và worker chạy chúng ở tiến trình riêng: `python -m tests.fake`."""

import asyncio
import signal
from datetime import timedelta
from typing import Any, Literal

from lecture_contract import TemporaryError
from lecture_core.config import Price, load_settings
from lecture_core.db import create_engine, create_sessions
from lecture_core.errors import ApiError
from lecture_core.lessons.models import Lesson
from lecture_core.runs.context import RunContext
from lecture_core.runs.kinds import Lane, RunKind, RunKinds, RunResult
from lecture_core.runs.models import Run, Slot
from lecture_core.runs.worker import Timing, Worker
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

# Ngắn để test chạy nhanh, nhưng mất nhịp vẫn gấp năm lần khoảng ghi nhịp.
TIMING = Timing(
    poll=timedelta(seconds=0.1),
    heartbeat=timedelta(seconds=0.2),
    stale=timedelta(seconds=1),
    retry_after=timedelta(seconds=0.2),
    reap=timedelta(seconds=0.2),
    drain=timedelta(seconds=0.3),
)


class Input(BaseModel):
    slide: str = "all"
    seconds: float = 0
    images: int = 1
    refund: int = 0
    # Lỗi ở lượt nào: mọi lượt, hay chỉ lượt đầu.
    fail: Literal["", "crash", "temporary", "temporary_once", "save"] = ""


# Số lần phần tốn tiền thật sự được làm, trong tiến trình này.
paid: list[str] = []


async def work(ctx: RunContext) -> RunResult:
    data: Input = ctx.input

    async def pay() -> dict[str, str]:
        paid.append(str(ctx.run_id))
        return {"slide": data.slide}

    await ctx.progress(10, "Đang làm")
    part = await ctx.part("one", pay)
    await asyncio.sleep(data.seconds)
    if data.fail == "crash":
        raise ValueError(f"nội dung bài: {data.slide}")
    async with ctx.db() as db:
        run = await db.get_one(Run, ctx.run_id)
    if data.fail == "temporary" or (data.fail == "temporary_once" and run.retries == 0):
        raise TemporaryError("quá tải")
    return RunResult(data={**part, "fail": data.fail}, refund=data.refund)


async def save(db: AsyncSession, lesson: Lesson, run: Run, data: Any) -> None:
    deck = dict(lesson.deck or {})
    deck[data["slide"]] = deck.get(data["slide"], 0) + 1
    lesson.deck = deck
    lesson.content_version += 1
    await db.flush()
    if data["fail"] == "save":
        raise ValueError("hỏng sau khi đã ghi bài")


async def has_title(db: AsyncSession, lesson: Lesson, data: Input) -> None:
    if not lesson.title:
        raise ApiError(409, "not_ready", "Bài chưa có tên.")


def kind(name: str, slot: Slot, lane: Lane, price: Price, limit: float = 30) -> RunKind:
    return RunKind(
        name=name,
        slot=slot,
        lane=lane,
        price=price,
        time_limit=timedelta(seconds=limit),
        input=Input,
        work=work,
        save=save if slot == Slot.CONTENT else None,
        check=has_title,
        count=lambda data: data.images,
    )


KINDS = RunKinds(
    [
        kind("write", Slot.CONTENT, Lane.COMPOSE, Price(cost=10)),
        kind("short", Slot.CONTENT, Lane.COMPOSE, Price(cost=10), limit=0.3),
        kind("free", Slot.CONTENT, Lane.COMPOSE, Price(cost=1, free_per_day=1)),
        kind("supply", Slot.SUPPLY, Lane.READ, Price(cost=0)),
        kind("film", Slot.VIDEO, Lane.VIDEO, Price(cost=15)),
    ]
)


async def main() -> None:
    settings = load_settings()
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    engine = create_engine(settings.database_url, idle_seconds=1)
    await Worker(settings, create_sessions(engine), KINDS, TIMING).run(stop)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
