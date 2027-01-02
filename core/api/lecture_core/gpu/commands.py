"""Bật, xem và tắt máy GPU: `lecture-core gpu up | status | down`."""

import asyncio
import time

from lecture_core.ai.errors import CallError
from lecture_core.config import Settings
from lecture_core.gpu.machine import PORTS, Gpu, Service

START_SECONDS = 25 * 60
NAMES = {Service.VOICE: "giọng đọc", Service.OCR: "đọc chữ"}
# Máy rơi vào các trạng thái này thì không bao giờ chạy được nữa (tài liệu của Vast).
DEAD = {"exited", "unknown", "offline"}

NO_ACCESS = {"vast_http_401", "vast_http_402", "vast_http_403"}


class StartFailed(Exception):
    pass


async def run(settings: Settings, command: str, tag: str, idle_minutes: int) -> None:
    if settings.vast_key is None:
        raise SystemExit("Chưa đặt LECTURE_VAST_KEY.")
    gpu = Gpu(settings.vast_key)
    try:
        if command == "up":
            await up(gpu, tag, idle_minutes)
        elif command == "down":
            await down(gpu)
        else:
            await status(gpu)
    except CallError as error:
        raise SystemExit(f"Không gọi được Vast.ai: {error.outcome}") from None
    finally:
        await gpu.close()


async def up(gpu: Gpu, tag: str, idle_minutes: int) -> None:
    if await gpu.machines():
        print("Đã có máy, không thuê thêm.")
        await status(gpu)
        return
    started = time.monotonic()
    try:
        await _rent(gpu, tag, idle_minutes)
        print("Đang tải image và nạp model, thường mất khoảng 10 phút...")
        await _wait_ready(gpu, started + START_SECONDS)
    except StartFailed as error:
        for machine in await gpu.machines():
            print(await gpu.read_log(machine))
        await down(gpu)
        raise SystemExit(f"{error} Đã trả máy, nhật ký của máy ở trên.") from None
    except BaseException:
        # Bấm Ctrl+C hay lỗi giữa chừng thì không để máy chạy tính tiền.
        await down(gpu)
        raise
    minutes = (time.monotonic() - started) / 60
    print(f"Sẵn sàng sau {minutes:.0f} phút. Máy tự trả sau {idle_minutes} phút không có việc.")


async def _rent(gpu: Gpu, tag: str, idle_minutes: int) -> None:
    for offer in await gpu.offers():
        try:
            await gpu.rent(offer, tag, idle_minutes)
        except CallError as error:
            # Lỗi tạm thời thì không chắc đã thuê được hay chưa. Sai khóa hay hết tiền thì thử máy
            # khác cũng vậy.
            if error.temporary or error.outcome in NO_ACCESS:
                raise
            print(f"Máy {offer.gpu_name} vừa có người thuê ({error.outcome}), thử máy khác.")
            continue
        place = offer.geolocation or "không rõ nơi"
        print(f"Đã thuê {offer.gpu_name}, {place}, {offer.dph_total:.3f} USD mỗi giờ.")
        return
    raise SystemExit("Lúc này không có máy nào đạt yêu cầu. Bạn thử lại sau ít phút.")


async def _wait_ready(gpu: Gpu, deadline: float) -> None:
    while True:
        try:
            if len(await gpu.ready()) == len(PORTS):
                return
            if any(machine.actual_status in DEAD for machine in await gpu.machines()):
                raise StartFailed("Máy hỏng khi đang bật.")
        except CallError as error:
            if not error.temporary:
                raise
        if time.monotonic() > deadline:
            raise StartFailed("Máy chưa sẵn sàng sau 25 phút.")
        await asyncio.sleep(10)


async def status(gpu: Gpu) -> None:
    machines = await gpu.machines()
    if not machines:
        print("Máy GPU đang tắt.")
        return
    for machine in machines:
        minutes = (time.time() - (machine.start_date or time.time())) / 60
        print(
            f"{machine.gpu_name}, {machine.dph_total or 0:.3f} USD mỗi giờ,"
            f" đã bật {minutes:.0f} phút ({machine.actual_status or 'đang tạo'})."
        )
    ready = await gpu.ready()
    for service, name in NAMES.items():
        print(f"- {name}: {'sẵn sàng' if service in ready else 'chưa sẵn sàng'}")


async def down(gpu: Gpu) -> None:
    """Trả mọi máy, rồi đợi tới khi hai lần hỏi liền đều không còn máy nào."""
    empty = 0
    for _ in range(20):
        try:
            machines = await gpu.machines()
            for machine in machines:
                await gpu.give_back(machine)
            empty = 0 if machines else empty + 1
        except CallError as error:
            print(f"Chưa trả được máy ({error.outcome}), đang thử lại...")
            empty = 0
        if empty == 2:
            print("Không còn máy nào, đã hết tính tiền.")
            return
        await asyncio.sleep(3)
    raise SystemExit("Máy CHƯA trả xong. Bạn kiểm tra ở https://cloud.vast.ai/instances/")
