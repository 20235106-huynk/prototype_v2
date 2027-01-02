"""Một mẫu lỗi cho cả API (spec/core/08, mục 5)."""

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException


class ApiError(Exception):
    """`message` hiện thẳng cho giáo viên; web xử lý theo `code`."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.details = dict(details or {})
        self.headers = dict(headers or {})

    def response(self) -> JSONResponse:
        body = {"code": self.code, "message": self.message, "details": self.details}
        return JSONResponse(body, self.status, self.headers)


def not_found() -> ApiError:
    """Dùng cả cho thứ có thật nhưng không phải của người hỏi."""
    return ApiError(404, "not_found", "Không tìm thấy nội dung này.")


def too_many_requests(message: str, retry_after: int) -> ApiError:
    return ApiError(429, "too_many_requests", message, headers={"Retry-After": str(retry_after)})


def file_too_large() -> ApiError:
    return ApiError(413, "file_too_large", "File quá lớn. Bạn chọn file dưới 25 MB.")


async def _api_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ApiError)
    return error.response()


async def _invalid_input(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    # Không trả lại giá trị đã gửi, vì trong đó có thể có mật khẩu.
    fields = [{"at": list(item["loc"]), "type": item["type"]} for item in error.errors()]
    message = "Thông tin gửi lên chưa đúng. Bạn xem lại các ô đã nhập."
    return ApiError(422, "invalid_input", message, {"fields": fields}).response()


async def _bad_data(_: Request, error: Exception) -> JSONResponse:
    """Giá trị mà PostgreSQL không lưu được, ví dụ ký tự rỗng trong chữ."""
    message = "Nội dung có ký tự không lưu được. Bạn xóa ký tự lạ rồi thử lại."
    return ApiError(422, "invalid_input", message).response()


async def _http_error(_: Request, error: Exception) -> JSONResponse:
    """Lỗi do khung web tự sinh, ví dụ sai đường dẫn."""
    assert isinstance(error, HTTPException)
    if error.status_code == 404:
        return not_found().response()
    if error.status_code == 413:
        return file_too_large().response()
    reply = ApiError(error.status_code, "bad_request", "Yêu cầu không hợp lệ.")
    reply.headers = dict(error.headers or {})
    return reply.response()


async def _crash(_: Request, error: Exception) -> JSONResponse:
    message = "Hệ thống gặp lỗi. Bạn thử lại sau ít phút."
    return ApiError(500, "internal_error", message).response()


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _invalid_input)
    app.add_exception_handler(DataError, _bad_data)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _crash)
