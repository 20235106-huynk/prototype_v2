"""Mở, nhận, kết thúc, dừng và thu hồi lần chạy.

Mọi hàm chạy trong giao dịch của nơi gọi, và không tự commit. Thứ tự khóa luôn là
bài → lần chạy → người dùng (spec/core/05, mục 5).
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ValidationError
from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.credits import service as credits
from lecture_core.errors import ApiError, not_found, too_many_requests
from lecture_core.gpu.machine import Service
from lecture_core.gpu.watch import service_off
from lecture_core.lessons.models import Lesson
from lecture_core.runs.kinds import RunKind, RunKinds, RunResult
from lecture_core.runs.models import ACTIVE, Run, RunStatus, Slot

MAX_OPENS_PER_MINUTE = 20
MAX_RETRIES = 1

# Kênh NOTIFY. Chỉ mang mã bài và mã lần chạy; dữ liệu đọc từ bảng.
QUEUED_CHANNEL = "run_queued"
CHANGED_CHANNEL = "run_changed"

BLOCKED_BY = {
    Slot.CONTENT: {Slot.CONTENT, Slot.SUPPLY},
    Slot.SUPPLY: {Slot.CONTENT},
    Slot.VIDEO: {Slot.VIDEO},
    Slot.FREE: set[Slot](),
}
BUSY_MESSAGES = {
    Slot.CONTENT: "Bài đang được AI làm. Bạn đợi xong rồi thử lại.",
    Slot.SUPPLY: "Học liệu đang được xử lý. Bạn đợi xong hoặc bỏ qua file đó.",
    Slot.VIDEO: "Video của bài đang được làm. Bạn đợi xong rồi thử lại.",
}


@dataclass(frozen=True)
class Failure:
    code: str
    message: str


CRASHED = Failure("internal_error", "Hệ thống gặp lỗi nên việc này chưa xong. Bạn thử lại sau.")
TOO_LONG = Failure("took_too_long", "Việc này chạy quá lâu nên đã dừng. Bạn thử lại sau.")
TOO_COSTLY = Failure(
    "cost_limit",
    "Việc này tốn hơn mức cho phép nên đã dừng. Bạn thử chọn ít trang hơn.",
)
SERVICE_OFF = Failure(
    "service_off", "Máy xử lý đang tắt nên việc này chưa làm được. Bạn thử lại sau."
)
NO_KIND = Failure("package_unavailable", "Môn của bài đang tắt nên việc này không chạy được.")


async def notify(db: AsyncSession, lesson_id: UUID, run_id: UUID, *channels: str) -> None:
    """PostgreSQL chỉ gửi đi khi giao dịch thành công."""
    for channel in channels:
        await db.execute(select(func.pg_notify(channel, f"{lesson_id} {run_id}")))


def _invalid_input(fields: list[dict[str, Any]]) -> ApiError:
    message = "Thông tin gửi lên chưa đúng. Bạn xem lại các ô đã nhập."
    return ApiError(422, "invalid_input", message, {"fields": fields})


def parse_input(kinds: RunKinds, name: str, data: dict[str, Any]) -> tuple[RunKind, BaseModel]:
    kind = kinds.get(name)
    if kind is None:
        raise _invalid_input([{"at": ["body", "kind"], "type": "unknown_kind"}])
    try:
        return kind, kind.input.model_validate(data)
    except ValidationError as error:
        raise _invalid_input(
            [{"at": ["body", "input", *e["loc"]], "type": e["type"]} for e in error.errors()]
        ) from None


async def _check_opens_per_minute(db: AsyncSession, user_id: UUID) -> None:
    """Gọi khi đang khóa người dùng, nên nhiều yêu cầu cùng lúc không lọt qua."""
    age = func.extract("epoch", func.clock_timestamp() - Run.created_at)
    oldest = await db.scalar(
        select(age)
        .where(Run.user_id == user_id, age < 60)
        .order_by(Run.created_at.desc())
        .offset(MAX_OPENS_PER_MINUTE - 1)
        .limit(1)
    )
    if oldest is not None:
        message = "Bạn vừa bấm quá nhiều lần. Bạn đợi một phút rồi thử lại."
        raise too_many_requests(message, max(1, round(60 - float(oldest))))


async def open_run(
    db: AsyncSession,
    user_id: UUID,
    lesson_id: UUID,
    kind: RunKind,
    data: BaseModel,
    expected_cost: int,
    request_id: UUID,
    ready: Collection[Service] = (),
) -> Run:
    """Giao dịch thành công là việc đã nằm trong hàng đợi và đã trừ credit.

    `ready` là các dịch vụ GPU đang bật.
    """
    query = select(Lesson).where(Lesson.id == lesson_id, Lesson.user_id == user_id)
    lesson = await db.scalar(
        query.with_for_update(key_share=True).execution_options(populate_existing=True)
    )
    if lesson is None:
        raise not_found()

    same_request = Run.user_id == user_id, Run.request_id == request_id
    if old := await db.scalar(select(Run).where(*same_request)):
        if (old.lesson_id, old.kind) != (lesson_id, kind.name):
            raise _request_reused()
        return old

    for needed in sorted(kind.needs):
        if needed not in ready:
            raise service_off(needed)
    active = select(Run.slot).where(Run.lesson_id == lesson_id, Run.status.in_(ACTIVE))
    busy = BLOCKED_BY[kind.slot] & {Slot(slot) for slot in await db.scalars(active)}
    if busy:
        slot = min(busy)
        raise ApiError(409, "run_active", BUSY_MESSAGES[slot], {"slot": slot})
    if kind.check:
        await kind.check(db, lesson, data)

    await credits.lock_user(db, user_id)
    await _check_opens_per_minute(db, user_id)
    day = credits.today()
    free = await credits.free_uses_left(db, user_id, kind.name, kind.price, day) > 0
    cost = 0 if free else kind.price.cost * kind.count(data)
    if cost != expected_cost:
        message = f"Giá của việc này giờ là {cost} credit. Bạn xem lại rồi bấm lần nữa."
        raise ApiError(409, "cost_changed", message, {"cost": cost})

    run = Run(
        id=uuid4(),
        created_at=func.clock_timestamp(),
        user_id=user_id,
        lesson_id=lesson_id,
        kind=kind.name,
        slot=kind.slot,
        request_id=request_id,
        input=data.model_dump(mode="json"),
        cost=cost,
    )
    db.add(run)
    try:
        await db.flush()
    except IntegrityError as error:
        # Cùng mã được gửi cho hai bài đúng một lúc; khóa bài không chặn được trường hợp này.
        if "uq_runs_user_id_request_id" in str(error):
            raise _request_reused() from None
        raise
    await credits.charge_run(db, user_id, run.id, kind.name, cost, day if free else None)
    await notify(db, run.lesson_id, run.id, QUEUED_CHANNEL, CHANGED_CHANNEL)
    await db.refresh(run)
    return run


def _request_reused() -> ApiError:
    message = "Yêu cầu này đã dùng cho việc khác. Bạn tải lại trang rồi thử lại."
    return ApiError(409, "request_reused", message)


async def claim(db: AsyncSession, kinds: Collection[str]) -> Run | None:
    """Nhận việc chờ lâu nhất. Hai worker không bao giờ nhận trùng."""
    waiting = (
        select(Run.id)
        .where(
            Run.status == RunStatus.QUEUED,
            Run.run_after <= func.clock_timestamp(),
            Run.kind.in_(kinds),
        )
        .order_by(Run.run_after, Run.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    run = await db.scalar(
        update(Run)
        .where(Run.id == waiting)
        .values(
            status=RunStatus.RUNNING,
            lease=Run.lease + 1,
            heartbeat_at=func.clock_timestamp(),
            message="",
        )
        .returning(Run)
    )
    if run:
        await notify(db, run.lesson_id, run.id, CHANGED_CHANNEL)
    return run


def _mine(run_id: UUID, lease: int) -> ColumnElement[bool]:
    return and_(Run.id == run_id, Run.lease == lease, Run.status == RunStatus.RUNNING)


async def beat(db: AsyncSession, run_id: UUID, lease: int) -> bool:
    """Ghi nhịp sống. Trả False khi lần chạy không còn là của worker này."""
    alive = update(Run).where(_mine(run_id, lease)).values(heartbeat_at=func.clock_timestamp())
    return await db.scalar(alive.returning(Run.id)) is not None


async def set_progress(
    db: AsyncSession, run_id: UUID, lease: int, percent: int, message: str
) -> bool:
    values = {"progress": max(0, min(100, percent)), "message": message}
    done = update(Run).where(_mine(run_id, lease)).values(**values)
    lesson_id = await db.scalar(done.returning(Run.lesson_id))
    if lesson_id is None:
        return False
    await notify(db, lesson_id, run_id, CHANGED_CHANNEL)
    return True


async def give_back(db: AsyncSession, run_id: UUID, lease: int) -> None:
    """Tắt worker để nâng cấp: việc về hàng đợi, không tính là một lượt thử."""
    back = update(Run).where(_mine(run_id, lease))
    back = back.values(status=RunStatus.QUEUED, heartbeat_at=None)
    if lesson_id := await db.scalar(back.returning(Run.lesson_id)):
        await notify(db, lesson_id, run_id, QUEUED_CHANNEL, CHANGED_CHANNEL)


async def _lock(db: AsyncSession, run_id: UUID) -> tuple[Lesson, Run] | None:
    """Khóa bài rồi khóa lần chạy, và đọc bản mới nhất của cả hai."""
    lesson = await db.scalar(
        select(Lesson)
        .where(Lesson.id == select(Run.lesson_id).where(Run.id == run_id).scalar_subquery())
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if lesson is None:
        return None
    run = await db.scalar(
        select(Run)
        .where(Run.id == run_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    return (lesson, run) if run else None


async def _end(
    db: AsyncSession, run: Run, status: RunStatus, *, refund: bool, failure: Failure | None = None
) -> None:
    run.status = status
    run.finished_at = func.clock_timestamp()
    run.heartbeat_at = None
    if failure:
        run.error_code, run.error_message = failure.code, failure.message
    if refund:
        run.refunded = run.cost
        await credits.refund_run(db, run.user_id, run.id, run.cost)
    await db.flush()
    await notify(db, run.lesson_id, run.id, CHANGED_CHANNEL)


async def finish(
    db: AsyncSession, kind: RunKind, run_id: UUID, lease: int, result: RunResult
) -> bool:
    """Ghi kết quả vào bài và đặt `completed` trong một giao dịch."""
    locked = await _lock(db, run_id)
    if locked is None:
        return False
    lesson, run = locked
    if run.status != RunStatus.RUNNING or run.lease != lease:
        return False
    if kind.save:
        await kind.save(db, lesson, run, result.data)
    run.progress = 100
    run.refunded = max(0, min(result.refund, run.cost))
    if run.refunded:
        await credits.refund_run(db, run.user_id, run.id, run.refunded)
    await _end(db, run, RunStatus.COMPLETED, refund=False)
    return True


async def fail(
    db: AsyncSession,
    run_id: UUID,
    lease: int,
    failure: Failure,
    *,
    retry_after: timedelta | None = None,
    stale_after: timedelta | None = None,
) -> None:
    """Có `retry_after` thì thử lại một lần; đã thử rồi hoặc không có thì hoàn credit.

    Bộ thu hồi đưa thêm `stale_after`: có nhịp sống mới trong lúc đợi khóa thì thôi.
    """
    locked = await _lock(db, run_id)
    if locked is None:
        return
    _, run = locked
    if run.status != RunStatus.RUNNING or run.lease != lease:
        return
    if stale_after is not None and not await db.scalar(
        select(is_stale(stale_after)).where(Run.id == run_id)
    ):
        return
    if retry_after is None or run.retries >= MAX_RETRIES:
        await _end(db, run, RunStatus.FAILED, refund=True, failure=failure)
        return
    run.status = RunStatus.QUEUED
    run.retries += 1
    run.run_after = func.clock_timestamp() + retry_after
    run.heartbeat_at = None
    run.message = "Gặp lỗi tạm thời, đang chờ thử lại"
    await db.flush()
    await notify(db, run.lesson_id, run.id, CHANGED_CHANNEL)


def is_stale(after: timedelta) -> ColumnElement[bool]:
    return and_(
        Run.status == RunStatus.RUNNING,
        or_(Run.heartbeat_at.is_(None), Run.heartbeat_at < func.clock_timestamp() - after),
    )


async def drop_unknown(db: AsyncSession, run_id: UUID) -> None:
    """Việc đang chờ của một package đã tắt: không ai nhận, nên đóng lại và hoàn credit."""
    locked = await _lock(db, run_id)
    if locked and locked[1].status == RunStatus.QUEUED:
        await _end(db, locked[1], RunStatus.FAILED, refund=True, failure=NO_KIND)


async def cancel(db: AsyncSession, user_id: UUID, run_id: UUID) -> Run:
    """Chưa bắt đầu thì hoàn đủ, đang chạy thì không hoàn. Đã kết thúc thì giữ nguyên."""
    locked = await _lock(db, run_id)
    if locked is None or locked[1].user_id != user_id:
        raise not_found()
    run = locked[1]
    if run.status in ACTIVE:
        refund = run.status == RunStatus.QUEUED
        await _end(db, run, RunStatus.CANCELLED, refund=refund)
        await db.refresh(run)
    return run
