"""Ứng dụng FastAPI của core."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from lecture_core.accounts.routes import router as accounts_router
from lecture_core.config import Settings, load_settings
from lecture_core.db import Db, create_engine, create_sessions
from lecture_core.errors import ApiError, add_error_handlers
from lecture_core.origin import OriginCheck
from lecture_core.packages.registry import Packages, load_packages, read_web_packages
from lecture_core.packages.routes import router as packages_router
from lecture_core.runs.kinds import RunKinds
from lecture_core.runs.routes import router as runs_router

API_PREFIX = "/api/v1"

health_router = APIRouter(tags=["health"])


# Thẻ A5 thêm việc kiểm kho file.
@health_router.get("/health")
async def health(db: Db) -> dict[str, str]:
    try:
        async with asyncio.timeout(3):
            await db.execute(text("SELECT 1"))
    except (SQLAlchemyError, TimeoutError):
        message = "Hệ thống đang bảo trì. Bạn thử lại sau ít phút."
        raise ApiError(503, "service_off", message, {"service": "database"}) from None
    return {"status": "ok"}


def create_app(
    settings: Settings | None = None,
    run_kinds: RunKinds | None = None,
    packages: Packages | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    engine = create_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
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
    # Các thẻ sau đưa loại việc của core và của package vào đây.
    app.state.run_kinds = run_kinds or RunKinds()
    app.state.sessions = create_sessions(engine)
    app.add_middleware(OriginCheck, origin=settings.web_origin)
    add_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health_router)
    api.include_router(accounts_router)
    api.include_router(runs_router)
    api.include_router(packages_router)
    app.include_router(api)
    return app
