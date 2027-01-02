"""Máy chủ web biết dịch vụ GPU nào đang bật, để không trừ credit cho việc chưa làm được."""

import asyncio
import logging

from lecture_core.ai.errors import CallError
from lecture_core.config import Settings
from lecture_core.errors import ApiError
from lecture_core.gpu.machine import Gpu, Service

log = logging.getLogger(__name__)

CHECK_SECONDS = 60

OFF_MESSAGES = {
    Service.OCR: "Máy đọc chữ trong ảnh đang tắt. Bạn báo quản trị viên bật máy rồi thử lại.",
    Service.VOICE: "Máy tạo giọng đọc đang tắt. Bạn báo quản trị viên bật máy rồi thử lại.",
}


def service_off(service: Service) -> ApiError:
    return ApiError(503, "service_off", OFF_MESSAGES[service], {"service": service})


class GpuWatch:
    def __init__(self, settings: Settings, gpu: Gpu | None = None) -> None:
        if gpu is None and settings.vast_key:
            gpu = Gpu(settings.vast_key)
        self._gpu = gpu
        # Bản giả thì lúc nào cũng nhận việc.
        self.ready = frozenset(Service) if settings.fake_gpu else frozenset[Service]()

    async def check(self) -> None:
        if self._gpu is None:
            return
        try:
            ready = await self._gpu.ready()
        except CallError as error:
            # Không biết chắc thì coi là tắt: thà báo chưa bật còn hơn nhận việc rồi bỏ dở.
            log.warning("Không hỏi được máy GPU: %s", error.outcome)
            ready = frozenset()
        if ready != self.ready:
            log.info("Dịch vụ GPU đang bật: %s", ", ".join(sorted(ready)) or "không có")
        self.ready = ready

    async def run(self) -> None:
        if self._gpu is None:
            return
        try:
            while True:
                try:
                    await self.check()
                except Exception as error:
                    log.error("Lỗi khi hỏi máy GPU: %s", type(error).__name__)
                    self.ready = frozenset()
                await asyncio.sleep(CHECK_SECONDS)
        finally:
            await self._gpu.close()
