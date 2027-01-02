"""Khai báo một loại việc. Core và package cùng khai theo mẫu này."""

from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from lecture_contract import Price
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.gpu.machine import Service
from lecture_core.lessons.models import Lesson
from lecture_core.runs.models import Run, Slot

if TYPE_CHECKING:
    from lecture_core.runs.context import RunContext


class Lane(StrEnum):
    """Mỗi nhóm có số chỗ riêng, để việc dài không chặn việc ngắn (spec/core/09, mục 3)."""

    COMPOSE = "compose"
    READ = "read"
    VIDEO = "video"


@dataclass(frozen=True)
class RunResult:
    # Đưa cho `save`, không lưu ở đâu khác.
    data: Any = None
    # Số credit hoàn cho phần không làm được, ví dụ 1 trong 3 hình bị lỗi.
    refund: int = 0


@dataclass(frozen=True)
class RunKind:
    name: str
    slot: Slot
    lane: Lane
    price: Price
    # Tính cho từng lượt chạy, không tính lúc chờ.
    time_limit: timedelta
    input: type[BaseModel]
    work: Callable[["RunContext"], Awaitable[RunResult]]
    # Ghi kết quả vào bài, trong cùng giao dịch đặt `completed`. Bài nhận được đang bị khóa và
    # là bản mới nhất.
    save: Callable[[AsyncSession, Lesson, Run, Any], Awaitable[None]] | None = None
    # Ném ApiError khi bài chưa đủ điều kiện để mở việc này.
    check: Callable[[AsyncSession, Lesson, Any], Awaitable[None]] | None = None
    # Dịch vụ GPU phải đang bật thì mới mở được việc này.
    needs: frozenset[Service] = frozenset()
    # Số lần tính giá, ví dụ số hình cần tạo.
    count: Callable[[Any], int] = lambda _: 1


class RunKinds(Mapping[str, RunKind]):
    def __init__(self, kinds: Iterable[RunKind] = ()) -> None:
        self._kinds: dict[str, RunKind] = {}
        for kind in kinds:
            if kind.name in self._kinds:
                raise ValueError(f"trùng loại việc {kind.name}")
            self._kinds[kind.name] = kind

    def __getitem__(self, name: str) -> RunKind:
        return self._kinds[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self._kinds)

    def __len__(self) -> int:
        return len(self._kinds)
