"""Ứng dụng FastAPI của core."""

from fastapi import APIRouter, FastAPI

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Lecture Studio",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    router = APIRouter(prefix=API_PREFIX)

    # Thẻ A3 thêm việc kiểm cơ sở dữ liệu, thẻ A5 thêm kho file.
    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app
