"""Cổng gọi model của một lần chạy: ép mẫu, thử lại, trần tiền, sổ chi phí."""

import asyncio
import base64
import binascii
import logging
import random
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lecture_core.ai import answers, fake
from lecture_core.ai.client import ModelClient
from lecture_core.ai.errors import BadFormat, CallError, CostLimit, Overloaded
from lecture_core.ai.models import AiCall
from lecture_core.config import Role, Settings
from lecture_core.gpu.machine import Gpu, GpuOff, Service

log = logging.getLogger(__name__)

# Số giây đợi trước lần thử thứ hai và thứ ba.
WAITS = (2.0, 8.0)
# Nhà cung cấp bảo đợi lâu hơn thế này thì trả chỗ cho việc khác, lần chạy tự thử lại sau.
LONGEST_WAIT = 30.0


@dataclass(frozen=True)
class Picture:
    data: bytes
    media_type: str


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost: Decimal | None = None


class Ai:
    def __init__(
        self,
        settings: Settings,
        client: ModelClient,
        sessions: async_sessionmaker[AsyncSession],
        run_id: UUID,
        gpu: Gpu | None = None,
    ) -> None:
        self._settings = settings
        self._client = client
        self._sessions = sessions
        self._run_id = run_id
        self._gpu = gpu

    @property
    def _is_fake(self) -> bool:
        return self._settings.ai_key is None

    async def ask[T: BaseModel](
        self,
        role: Literal["writer", "checker", "vision"],
        instructions: str,
        content: str | Sequence[str | Picture],
        *,
        sample: T,
    ) -> T:
        """Hỏi model và nhận câu trả lời cùng kiểu với `sample`. Bản giả trả chính `sample`.

        Chữ lấy từ tài liệu chỉ để ở `content`, không ghép vào `instructions`.
        """
        answer = type(sample)
        if self._is_fake:
            await self._record_fake(role)
            return answer.model_validate_json(sample.model_dump_json())
        config = self._settings.models[role]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": f"{instructions}\n\n{answers.describe_schema(answer)}"},
            {"role": "user", "content": _content(content)},
        ]
        body = {
            "model": config.model,
            "max_tokens": config.max_output_tokens,
            "response_format": answers.response_format(answer, config.json_schema),
            **config.options,
        }

        async def once() -> T:
            return await self._call(
                role,
                "/chat/completions",
                {**body, "messages": messages},
                lambda data: answers.read_answer(data, answer),
            )

        try:
            return await once()
        except BadFormat as error:
            messages += [
                {"role": "assistant", "content": error.answer or "(trống)"},
                {
                    "role": "user",
                    "content": f"Câu trả lời chưa đúng mẫu:\n{error.problems}\n"
                    "Trả lại toàn bộ đối tượng JSON đã sửa, không kèm lời giải thích.",
                },
            ]
        return await once()

    async def draw(self, prompt: str) -> bytes:
        """Tạo một hình. Người gọi tự kiểm loại file trước khi lưu."""
        if self._is_fake:
            await self._record_fake("image")
            return fake.picture()
        config = self._settings.models["image"]
        body = {"model": config.model, "prompt": prompt, **config.options}
        return await self._call("image", "/images/generations", body, _read_picture)

    async def read_page(self, page: Picture) -> str:
        """Chữ trong ảnh một trang, dạng Markdown. Trang không có chữ thì trả chuỗi rỗng."""
        if self._settings.fake_gpu:
            await self._record_fake("ocr")
            return fake.PAGE_TEXT
        payload = {"image_base64": base64.b64encode(page.data).decode()}
        return await self._call_gpu(Service.OCR, payload, _read_text)

    async def speak(self, text: str, voice: str, speed: float = 1.0) -> bytes:
        """Giọng đọc, dạng WAV."""
        if self._settings.fake_gpu:
            await self._record_fake("voice")
            return fake.speech(text, speed)
        payload = {"text": text, "voice": voice, "speed": speed}
        return await self._call_gpu(Service.VOICE, payload, _read_speech)

    async def _call[T](
        self,
        role: Role,
        path: str,
        body: dict[str, Any],
        read: Callable[[dict[str, Any]], T],
    ) -> T:
        config = self._settings.models[role]
        return await self._send(
            role, config.model, lambda: self._client.post(config, path, body), read
        )

    async def _call_gpu[T](
        self, service: Service, payload: dict[str, Any], read: Callable[[dict[str, Any]], T]
    ) -> T:
        async def once() -> dict[str, Any]:
            if self._gpu is None:
                raise GpuOff(service)
            return await self._gpu.call(service, payload)

        return await self._send(service.value, "gpu", once, read)

    async def _send[T](
        self,
        role: Role,
        model: str,
        send: Callable[[], Awaitable[dict[str, Any]]],
        read: Callable[[dict[str, Any]], T],
    ) -> T:
        """Gọi, thử lại lỗi tạm thời, và ghi sổ từng lần."""
        for wait in (*WAITS, None):
            await self._check_limit()
            started = time.monotonic()
            usage = Usage()
            try:
                data = await send()
                usage = self._usage(role, data)
                result = read(data)
            except CallError as error:
                await self._record(role, model, error.outcome, started, usage)
                log.warning("Gọi %s (%s) hỏng: %s", role, model, error.outcome)
                if not error.temporary:
                    raise
                pause = max(wait or 0, error.retry_after or 0)
                if wait is None or pause > LONGEST_WAIT:
                    raise Overloaded(error.outcome) from None
            else:
                await self._record(role, model, "ok", started, usage)
                if usage.cost is None:
                    log.error("Không biết giá của %s nên trần tiền không tính được", model)
                return result
            # Lệch nhau một chút để các phần soạn song song không dồn vào cùng lúc.
            await asyncio.sleep(pause * random.uniform(1, 1.25))
        raise AssertionError

    async def _check_limit(self) -> None:
        """Kiểm trước mỗi lần gọi, tính cả tiền của lượt thử trước.

        Các lần gọi đang chạy song song chưa có giá, nên số tiền thật có thể vượt trần một ít.
        """
        async with self._sessions() as db:
            total = select(func.sum(AiCall.cost)).where(AiCall.run_id == self._run_id)
            spent = await db.scalar(total) or Decimal(0)
        if spent >= self._settings.run_cost_limit:
            log.error("Lần chạy %s chạm trần tiền: đã tiêu %s USD", self._run_id, spent)
            raise CostLimit

    def _usage(self, role: Role, data: dict[str, Any]) -> Usage:
        if role in Service:
            return Usage(cost=Decimal(0))  # máy GPU trả tiền theo giờ, không theo lần gọi
        found = data.get("usage")
        if not isinstance(found, dict):
            found = {}
        tokens_in, tokens_out = (
            int(found.get(name) or 0) for name in ("prompt_tokens", "completion_tokens")
        )
        config = self._settings.models[role]
        if found.get("cost") is not None:
            cost = Decimal(str(found["cost"]))
        elif config.input_price is not None and config.output_price is not None:
            cost = (tokens_in * config.input_price + tokens_out * config.output_price) / 1_000_000
        else:
            cost = None
        return Usage(tokens_in, tokens_out, cost)

    async def _record(
        self, role: Role, model: str, outcome: str, started: float, usage: Usage
    ) -> None:
        async with self._sessions.begin() as db:
            db.add(
                AiCall(
                    run_id=self._run_id,
                    role=role,
                    model=model,
                    outcome=outcome,
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    milliseconds=int((time.monotonic() - started) * 1000),
                    cost=usage.cost,
                )
            )

    async def _record_fake(self, role: Role) -> None:
        await self._record(role, "fake", "ok", time.monotonic(), Usage(cost=Decimal(0)))


def _content(content: str | Sequence[str | Picture]) -> str | list[dict[str, Any]]:
    if isinstance(content, str):
        return content
    parts: list[dict[str, Any]] = []
    for item in content:
        if isinstance(item, str):
            parts.append({"type": "text", "text": item})
        else:
            url = f"data:{item.media_type};base64,{base64.b64encode(item.data).decode()}"
            parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def _read_picture(data: dict[str, Any]) -> bytes:
    try:
        picture = base64.b64decode(data["data"][0]["b64_json"], validate=True)
    except (KeyError, IndexError, TypeError, binascii.Error):
        picture = b""
    if not picture:
        raise CallError("bad_reply", temporary=True)
    return picture


def _read_text(result: dict[str, Any]) -> str:
    text = result.get("markdown")
    if not isinstance(text, str):
        raise CallError("bad_reply", temporary=True)
    return text


def _read_speech(result: dict[str, Any]) -> bytes:
    try:
        speech = base64.b64decode(result["audio_base64"], validate=True)
    except (KeyError, TypeError, ValueError):
        speech = b""
    if not speech:
        raise CallError("bad_reply", temporary=True)
    return speech
