import asyncio
from collections.abc import AsyncIterator, Collection
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts.routes import CurrentUser
from lecture_core.credits.service import free_uses_left, today
from lecture_core.db import Db
from lecture_core.errors import ApiError, not_found
from lecture_core.gpu.machine import Service
from lecture_core.gpu.watch import OFF_MESSAGES
from lecture_core.lessons.models import Lesson
from lecture_core.lessons.routes import OwnLesson
from lecture_core.runs import service
from lecture_core.runs.channel import RunChannel
from lecture_core.runs.kinds import RunKinds
from lecture_core.runs.models import ACTIVE, Run, RunStatus

router = APIRouter(tags=["runs"])

# Kênh mở lâu hơn thế này thì đóng; trình duyệt tự mở lại và được kiểm đăng nhập lần nữa.
CHANNEL_SECONDS = 30 * 60


def get_kinds(request: Request) -> RunKinds:
    kinds: RunKinds = request.app.state.run_kinds
    return kinds


def get_ready(request: Request) -> frozenset[Service]:
    """Các dịch vụ GPU đang bật, theo lần hỏi gần nhất."""
    ready: frozenset[Service] = request.app.state.gpu_watch.ready
    return ready


ReadyServices = Annotated[frozenset[Service], Depends(get_ready)]


class RunInput(BaseModel):
    kind: str
    input: dict[str, Any] = {}
    # Giá giáo viên đã thấy trên nút.
    expected_cost: int = Field(ge=0)
    # Mỗi lần bấm một mã; gửi lại cùng mã thì nhận lại lần chạy cũ.
    request_id: UUID


class RunError(BaseModel):
    code: str
    message: str


class RunView(BaseModel):
    id: UUID
    lesson_id: UUID
    kind: str
    status: RunStatus
    progress: int
    message: str
    cost: int
    refunded: int
    error: RunError | None
    created_at: datetime
    finished_at: datetime | None

    @classmethod
    def of(cls, run: Run) -> "RunView":
        error = None
        if run.error_code:
            error = RunError(code=run.error_code, message=run.error_message or "")
        return cls(
            id=run.id,
            lesson_id=run.lesson_id,
            kind=run.kind,
            status=RunStatus(run.status),
            progress=run.progress,
            message=run.message,
            cost=run.cost,
            refunded=run.refunded,
            error=error,
            created_at=run.created_at,
            finished_at=run.finished_at,
        )


class LessonRuns(BaseModel):
    """Trạng thái lúc này của một bài: các lần chạy chưa xong và số bản của nội dung."""

    runs: list[RunView]
    content_version: int


class Cost(BaseModel):
    kind: str
    # Giá cho một lần, hoặc cho một hình với việc tạo hình.
    cost: int
    # Số lượt còn được miễn phí hôm nay.
    free_left: int
    # Lý do chưa bấm được, ví dụ máy GPU đang tắt.
    unavailable: str | None


async def _read(
    db: AsyncSession, lesson_id: UUID, changed: Collection[UUID] = ()
) -> tuple[int, list[RunView]]:
    """Số bản của bài, và các lần chạy đang hoạt động hoặc vừa đổi."""
    version = await db.scalar(select(Lesson.content_version).where(Lesson.id == lesson_id))
    wanted = Run.id.in_(changed) if changed else Run.status.in_(ACTIVE)
    runs = await db.scalars(
        select(Run).where(Run.lesson_id == lesson_id, wanted).order_by(Run.created_at)
    )
    return version or 0, [RunView.of(run) for run in runs]


@router.get("/lessons/{lesson_id}/runs")
async def active_runs(lesson: OwnLesson, db: Db) -> LessonRuns:
    """Dùng thay kênh tiến độ khi không mở được kênh."""
    version, runs = await _read(db, lesson.id)
    return LessonRuns(runs=runs, content_version=version)


@router.get("/lessons/{lesson_id}/costs")
async def costs(
    lesson: OwnLesson,
    db: Db,
    kinds: Annotated[RunKinds, Depends(get_kinds)],
    ready: ReadyServices,
) -> list[Cost]:
    day = today()
    return [
        Cost(
            kind=kind.name,
            cost=kind.price.cost,
            free_left=await free_uses_left(db, lesson.user_id, kind.name, kind.price, day),
            unavailable=next((OFF_MESSAGES[name] for name in sorted(kind.needs - ready)), None),
        )
        for kind in kinds.values()
    ]


async def _watchable(request: Request, lesson: OwnLesson, db: Db) -> UUID:
    """Kiểm trước khi bắt đầu gửi, vì gửi rồi thì không đổi được mã trả lời."""
    # Kênh mở rất lâu: trả kết nối cơ sở dữ liệu lại ngay.
    await db.close()
    channel: RunChannel = request.app.state.run_channel
    if not channel.listening:
        message = "Chưa xem được tiến độ. Trang sẽ tự thử lại."
        raise ApiError(503, "service_off", message, {"service": "events"})
    return lesson.id


@router.get("/lessons/{lesson_id}/events", response_class=EventSourceResponse)
async def events(
    request: Request, lesson_id: Annotated[UUID, Depends(_watchable)]
) -> AsyncIterator[ServerSentEvent]:
    """Kênh tiến độ (spec/core/08, mục 4). FastAPI tự gửi dòng giữ kết nối mỗi 15 giây."""
    channel: RunChannel = request.app.state.run_channel
    sessions = request.app.state.sessions
    # Nghe trước rồi mới đọc, nên việc đổi đúng lúc này không bị sót.
    with channel.watch(lesson_id) as watcher:
        async with sessions() as db:
            version, runs = await _read(db, lesson_id)
        yield ServerSentEvent(event="snapshot", data=LessonRuns(runs=runs, content_version=version))
        end = asyncio.get_running_loop().time() + CHANNEL_SECONDS
        while not watcher.lost:
            try:
                async with asyncio.timeout_at(end):
                    changed = await watcher.wait()
            except TimeoutError:
                return
            if not changed:
                continue
            async with sessions() as db:
                new_version, runs = await _read(db, lesson_id, changed)
            for run in runs:
                yield ServerSentEvent(event="run", data=run)
            if new_version != version:
                version = new_version
                yield ServerSentEvent(event="lesson", data={"content_version": version})


@router.post("/lessons/{lesson_id}/runs", status_code=202)
async def open_run(
    lesson_id: UUID,
    body: RunInput,
    db: Db,
    user: CurrentUser,
    kinds: Annotated[RunKinds, Depends(get_kinds)],
    ready: ReadyServices,
) -> RunView:
    kind, data = service.parse_input(kinds, body.kind, body.input)
    run = await service.open_run(
        db, user.id, lesson_id, kind, data, body.expected_cost, body.request_id, ready
    )
    await db.commit()
    return RunView.of(run)


@router.get("/runs/{run_id}")
async def get_run(run_id: UUID, db: Db, user: CurrentUser) -> RunView:
    run = await db.get(Run, run_id)
    if run is None or run.user_id != user.id:
        raise not_found()
    return RunView.of(run)


@router.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: UUID, db: Db, user: CurrentUser) -> RunView:
    run = await service.cancel(db, user.id, run_id)
    await db.commit()
    return RunView.of(run)
