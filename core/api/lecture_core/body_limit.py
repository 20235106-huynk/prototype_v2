"""Cắt yêu cầu quá lớn ngay khi đang nhận, trước khi nó chiếm đĩa hay bộ nhớ."""

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from lecture_core.errors import file_too_large

# Dư một chút so với 25 MB cho phần bao ngoài của biểu mẫu.
UPLOAD_LIMIT = 26 * 1024 * 1024
JSON_LIMIT = 4 * 1024 * 1024


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        is_upload = headers.get("content-type", "").startswith("multipart/form-data")
        limit = UPLOAD_LIMIT if is_upload else JSON_LIMIT
        declared = headers.get("content-length", "")
        if declared.isdigit() and int(declared) > limit:
            await file_too_large().response()(scope, receive, send)
            return

        seen = 0

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > limit:
                # FastAPI chỉ để nguyên HTTPException khi lỗi lúc đọc thân yêu cầu.
                raise HTTPException(413)
            return message

        await self.app(scope, counted, send)
