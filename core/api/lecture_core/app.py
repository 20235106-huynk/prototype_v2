"""Ứng dụng FastAPI của core."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from lecture_core.accounts.routes import router as accounts_router
from lecture_core.body_limit import BodyLimit
from lecture_core.config import API_PREFIX, Settings, load_settings
from lecture_core.db import Db, create_engine, create_sessions
from lecture_core.errors import ApiError, add_error_handlers
from lecture_core.files.routes import Files, local_router
from lecture_core.files.routes import router as files_router
from lecture_core.files.service import storage_off
from lecture_core.files.storage import LocalStorage, StorageError, create_storage
from lecture_core.gpu.watch import GpuWatch
from lecture_core.lessons.blocks import Blocks
from lecture_core.lessons.core_blocks import CORE_BLOCKS
from lecture_core.lessons.routes import router as lessons_router
from lecture_core.origin import OriginCheck
from lecture_core.packages.registry import Packages, load_packages, read_web_packages
from lecture_core.packages.routes import router as packages_router
from lecture_core.runs.channel import RunChannel
from lecture_core.runs.kinds import RunKinds
from lecture_core.runs.routes import router as runs_router

health_router = APIRouter(tags=["health"])


@health_router.get("/health")
async def health(db: Db, storage: Files) -> dict[str, str]:
    try:
        async with asyncio.timeout(3):
            await db.execute(text("SELECT 1"))
    except (SQLAlchemyError, TimeoutError):
        message = "Hệ thống đang bảo trì. Bạn thử lại sau ít phút."
        raise ApiError(503, "service_off", message, {"service": "database"}) from None
    try:
        async with asyncio.timeout(5):
            await storage.check()
    except (StorageError, TimeoutError):
        raise storage_off() from None
    return {"status": "ok"}


def create_app(
    settings: Settings | None = None,
    run_kinds: RunKinds | None = None,
    packages: Packages | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    engine = create_engine(settings.database_url)
    channel = RunChannel(settings.database_url)
    gpu_watch = GpuWatch(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(channel.run()), asyncio.create_task(gpu_watch.run())]
        yield
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await engine.dispose()

    app = FastAPI(
        title="AI Lecture Studio",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.packages = packages or load_packages(
        web=read_web_packages(settings.web_packages_file)
    )
    app.state.blocks = Blocks(
        [
            *CORE_BLOCKS,
            *(block for package in app.state.packages.on.values() for block in package.blocks),
        ]
    )
    # Các thẻ sau đưa loại việc của core và của package vào đây.
    app.state.run_kinds = run_kinds or RunKinds()
    app.state.run_channel = channel
    app.state.gpu_watch = gpu_watch
    app.state.sessions = create_sessions(engine)
    app.state.storage = create_storage(settings, API_PREFIX)
    app.add_middleware(BodyLimit)
    app.add_middleware(OriginCheck, origin=settings.web_origin)
    add_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health_router)
    api.include_router(accounts_router)
    api.include_router(lessons_router)
    api.include_router(runs_router)
    api.include_router(packages_router)
    if isinstance(app.state.storage, LocalStorage):
        api.include_router(local_router)
    api.include_router(files_router)
    app.include_router(api)
    return app
