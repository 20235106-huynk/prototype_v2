"""Các loại việc của core. `api` và `worker` cùng dựng danh sách này.

Thẻ E1 thêm việc của package.
"""

from datetime import timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.compose import outline, slides
from lecture_core.config import Settings
from lecture_core.lessons.blocks import Blocks
from lecture_core.lessons.models import Lesson
from lecture_core.packages.registry import Packages
from lecture_core.runs.kinds import Lane, RunKind, RunKinds
from lecture_core.runs.models import Slot


def create_kinds(settings: Settings, packages: Packages, blocks: Blocks) -> RunKinds:
    async def outline_ready(_: AsyncSession, lesson: Lesson, __: Any) -> None:
        outline.check_outline(packages, lesson)

    async def slides_ready(_: AsyncSession, lesson: Lesson, __: Any) -> None:
        slides.check_slides(packages, lesson)

    return RunKinds(
        [
            RunKind(
                name="outline",
                slot=Slot.CONTENT,
                lane=Lane.COMPOSE,
                price=settings.prices["outline"],
                time_limit=timedelta(minutes=10),
                input=outline.NoInput,
                work=lambda ctx: outline.compose_outline(ctx, packages),
                save=outline.save_outline,
                check=outline_ready,
            ),
            RunKind(
                name="slides",
                slot=Slot.CONTENT,
                lane=Lane.COMPOSE,
                price=settings.prices["slides"],
                time_limit=timedelta(minutes=30),
                input=outline.NoInput,
                work=lambda ctx: slides.compose_slides(ctx, packages, blocks, settings),
                save=slides.save_slides,
                check=slides_ready,
            ),
        ]
    )
