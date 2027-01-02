"""Gửi một yêu cầu tới nhà cung cấp theo chuẩn API của OpenAI, và phân loại lỗi."""

import asyncio
from http import HTTPStatus
from typing import Any

import httpx2

from lecture_core.ai.errors import CallError
from lecture_core.config import ModelConfig, Settings


class ModelClient:
    def __init__(
        self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        # Giờ hạn tính cho cả lần gọi, ở `post`. Giờ hạn từng chặng của httpx2 không ngắt được
        # model viết mãi, vì dữ liệu vẫn nhỏ giọt về.
        timeout = httpx2.Timeout(None, connect=10)
        self._http = httpx2.AsyncClient(timeout=timeout, transport=transport)

    async def close(self) -> None:
        await self._http.aclose()

    async def post(self, config: ModelConfig, path: str, body: dict[str, Any]) -> dict[str, Any]:
        key = config.key or self._settings.ai_key
        assert key
        url = (config.url or self._settings.ai_url).rstrip("/") + path
        headers = {"Authorization": f"Bearer {key.get_secret_value()}"}
        try:
            async with asyncio.timeout(config.timeout_seconds):
                response = await self._http.post(url, json=body, headers=headers)
        except (TimeoutError, httpx2.TimeoutException):
            raise CallError("timeout", temporary=True) from None
        except httpx2.TransportError:
            raise CallError("network", temporary=True) from None
        if response.status_code != HTTPStatus.OK:
            raise _http_error(response.status_code, response.headers)
        try:
            data = response.json()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            # Ví dụ trang báo lỗi của máy trung gian.
            raise CallError("bad_reply", temporary=True)
        return data


def _http_error(status: int, headers: httpx2.Headers) -> CallError:
    try:
        retry_after = float(headers.get("retry-after", ""))
    except ValueError:
        retry_after = None
    temporary = is_temporary(status)
    # OpenRouter trả 402 kèm giờ đợi khi các yêu cầu đang chạy tạm giữ hết tiền.
    if status == HTTPStatus.PAYMENT_REQUIRED and retry_after:
        temporary = True
    if headers.get("x-should-retry") == "false":
        temporary = False
    return CallError(f"http_{status}", temporary=temporary, retry_after=retry_after)


def is_temporary(status: int) -> bool:
    return status in (408, 429) or status >= 500
