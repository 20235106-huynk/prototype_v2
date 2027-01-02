"""Chặn trang web khác gửi lệnh thay đổi dữ liệu bằng cookie của giáo viên."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from lecture_core.errors import ApiError

READ_ONLY = {"GET", "HEAD", "OPTIONS"}


class OriginCheck:
    def __init__(self, app: ASGIApp, origin: str) -> None:
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in READ_ONLY
            and Headers(scope=scope).get("origin") != self.origin
        ):
            message = "Yêu cầu không đến từ trang web của hệ thống. Bạn tải lại trang rồi thử lại."
            await ApiError(403, "bad_origin", message).response()(scope, receive, send)
            return
        await self.app(scope, receive, send)
