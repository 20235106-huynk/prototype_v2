from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from lecture_core.accounts.routes import CurrentUser
from lecture_core.db import Db
from lecture_core.errors import not_found
from lecture_core.runs import service
from lecture_core.runs.kinds import RunKinds
from lecture_core.runs.models import Run, RunStatus

router = APIRouter(tags=["runs"])


def get_kinds(request: Request) -> RunKinds:
    kinds: RunKinds = request.app.state.run_kinds
    return kinds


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


@router.post("/lessons/{lesson_id}/runs", status_code=202)
async def open_run(
    lesson_id: UUID,
    body: RunInput,
    db: Db,
    user: CurrentUser,
    kinds: Annotated[RunKinds, Depends(get_kinds)],
) -> RunView:
    kind, data = service.parse_input(kinds, body.kind, body.input)
    run = await service.open_run(
        db, user.id, lesson_id, kind, data, body.expected_cost, body.request_id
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
