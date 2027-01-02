"""Máy GPU thuê theo giờ ở Vast.ai: tìm, thuê, trả, và gửi việc tới nó.

Một máy chạy cả đọc chữ lẫn giọng đọc, mỗi dịch vụ một cổng. Máy tự trả khi lâu không có việc;
phần đó nằm trong image.
"""

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import ssl
from enum import StrEnum
from http import HTTPStatus
from typing import Any

import httpx2
from pydantic import BaseModel, SecretStr, TypeAdapter

from lecture_core.ai.client import is_temporary
from lecture_core.ai.errors import CallError

log = logging.getLogger(__name__)

VAST = "https://console.vast.ai"
# Khác nhãn của v1, để hai bản không dùng hay trả nhầm máy của nhau.
LABEL = "lecture-v2-gpu"
IMAGE = "ghcr.io/20235106-huynk/lecture-gpu-worker"
# Bản đã chạy trên máy thật ở v1. Thẻ C2 và D1 đổi image thì thử bằng `--tag` trước.
IMAGE_TAG = "3e6d15ce5e9405d6c95740ccbc769c670a2c417a"
DISK_GB = 50
MAX_USD_PER_HOUR = 0.45
# Một việc, tính cả lúc xếp hàng trong máy.
CALL_SECONDS = 240


class Service(StrEnum):
    """Trùng tên vai ở `config.Role`."""

    OCR = "ocr"
    VOICE = "voice"


# Cổng do image quy định.
PORTS = {Service.VOICE: 3001, Service.OCR: 3002}

# Máy đã được Vast xác minh, driver đủ mới cho image, mạng đủ nhanh để tải image 18 GB.
SEARCH = {
    "verified": {"eq": True},
    "rentable": {"eq": True},
    "rented": {"eq": False},
    "num_gpus": {"eq": 1},
    "gpu_ram": {"gte": 15_000},
    "cpu_arch": {"eq": "amd64"},
    "cuda_max_good": {"gte": 12.9},
    "cpu_cores_effective": {"gte": 6},
    "reliability2": {"gte": 0.99},
    "inet_down": {"gte": 1000},
    "direct_port_count": {"gte": len(PORTS)},
    "dph_total": {"lte": MAX_USD_PER_HOUR},
    "gpu_name": {
        "in": [
            "RTX A4000",
            "RTX A4500",
            "RTX A5000",
            "RTX 3090",
            "RTX 4060 Ti",
            "RTX 4080",
            "RTX 4090",
        ]
    },
    "allocated_storage": DISK_GB,
    "order": [["dph_total", "asc"]],
    "limit": 10,
    "type": "ondemand",
}


class GpuOff(CallError):
    """Chưa ai bật máy, hoặc máy vừa bị trả."""

    def __init__(self, service: Service) -> None:
        super().__init__("off")
        self.service = service


class Offer(BaseModel):
    id: int
    gpu_name: str
    dph_total: float
    geolocation: str | None = None


class Port(BaseModel):
    HostPort: int


class Machine(BaseModel):
    id: int
    gpu_name: str | None = None
    dph_total: float | None = None
    start_date: float | None = None
    actual_status: str | None = None
    public_ipaddr: str | None = None
    ports: dict[str, list[Port] | None] | None = None

    def url(self, service: Service) -> str | None:
        """None khi máy còn đang tải image."""
        ports = (self.ports or {}).get(f"{PORTS[service]}/tcp")
        address = (self.public_ipaddr or "").strip()
        if self.actual_status != "running" or not ports or not address:
            return None
        # Bài của giáo viên chỉ được gửi ra một máy trên internet, không vào mạng nội bộ.
        if not ipaddress.ip_address(address).is_global:
            log.error("Bỏ qua máy GPU %s vì địa chỉ không phải của internet", self.id)
            return None
        return f"https://{address}:{ports[0].HostPort}/"


class Gpu:
    def __init__(self, key: SecretStr, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        secret = key.get_secret_value()
        self._transport = transport
        self._vast = httpx2.AsyncClient(
            base_url=VAST,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=30,
            transport=transport,
        )
        # Máy thuê chỉ nhận khóa tính ra từ khóa tài khoản, không bao giờ nhận khóa tài khoản.
        self._worker_key = hmac.new(secret.encode(), LABEL.encode(), hashlib.sha256).hexdigest()
        self._machine: httpx2.AsyncClient | None = None
        self._connecting = asyncio.Lock()
        self._urls: dict[Service, str] = {}

    async def close(self) -> None:
        await self._vast.aclose()
        if self._machine:
            await self._machine.aclose()

    # Gọi Vast

    async def _ask_vast(self, method: str, path: str, **body: Any) -> Any:
        try:
            response = await self._vast.request(method, path, **body)
        except httpx2.TransportError:
            raise CallError("network", temporary=True) from None
        status = response.status_code
        if status != HTTPStatus.OK:
            raise CallError(f"vast_http_{status}", temporary=is_temporary(status))
        try:
            return response.json()
        except ValueError:
            raise CallError("bad_reply", temporary=True) from None

    async def machines(self) -> list[Machine]:
        chosen = {"select_filters": json.dumps({"label": {"eq": LABEL}}), "limit": 25}
        data = await self._ask_vast("GET", "/api/v1/instances/", params=chosen)
        return _read(list[Machine], data, "instances")

    async def offers(self) -> list[Offer]:
        """Các máy đạt yêu cầu, rẻ nhất trước."""
        return _read(
            list[Offer], await self._ask_vast("POST", "/api/v0/bundles/", json=SEARCH), "offers"
        )

    async def rent(self, offer: Offer, tag: str, idle_minutes: int) -> None:
        """Bắt đầu tính tiền từ đây."""
        ports = {f"-p {port}:{port}": "1" for port in PORTS.values()}
        secrets = {"WORKER_TOKEN": self._worker_key, "IDLE_MINUTES": str(idle_minutes)}
        order = {
            "client_id": "me",
            "image": f"{IMAGE}:{tag}",
            "disk": DISK_GB,
            "label": LABEL,
            "env": ports | secrets,
            "runtype": "args",
            "args": ["bash", "/app/common/start.sh"],
            "cancel_unavail": True,
        }
        await self._ask_vast("PUT", f"/api/v0/asks/{offer.id}/", json=order)

    async def give_back(self, machine: Machine) -> None:
        await self._ask_vast("DELETE", f"/api/v0/instances/{machine.id}/", json={})

    async def read_log(self, machine: Machine) -> str:
        path = f"/api/v0/instances/request_logs/{machine.id}/"
        url = (await self._ask_vast("PUT", path, json={"tail": "60"})).get("result_url")
        # File nhật ký nằm ở kho khác, nên không gửi kèm khóa. Vài giây sau mới có.
        async with httpx2.AsyncClient(timeout=10, transport=self._transport) as http:
            for _ in range(10):
                await asyncio.sleep(1)
                response = await http.get(url)
                if response.status_code == HTTPStatus.OK:
                    return response.text
        return "(chưa lấy được nhật ký)"

    # Gọi máy đang thuê

    async def _machine_http(self) -> httpx2.AsyncClient:
        """Chứng chỉ của máy do Vast ký, nên chỉ tin chứng chỉ gốc của họ."""
        async with self._connecting:
            if self._machine is None:
                try:
                    response = await self._vast.get("/static/jvastai_root.cer")
                    response.raise_for_status()
                except httpx2.HTTPError:
                    raise CallError("network", temporary=True) from None
                trust = ssl.create_default_context(cadata=response.text)
                # Chứng chỉ gốc này thiếu một cờ mà chế độ nghiêm ngặt đòi. Chữ ký và địa chỉ của
                # máy vẫn được kiểm.
                trust.verify_flags &= ~ssl.VERIFY_X509_STRICT
                self._machine = httpx2.AsyncClient(
                    verify=trust,
                    headers={"Authorization": f"Bearer {self._worker_key}"},
                    timeout=httpx2.Timeout(None, connect=10),
                    transport=self._transport,
                )
            return self._machine

    async def ready(self) -> frozenset[Service]:
        """Các dịch vụ đã nạp xong model và nhận việc được."""
        machines = await self.machines()
        urls = [(name, url) for one in machines for name in PORTS if (url := one.url(name))]
        if not urls:
            return frozenset()
        http = await self._machine_http()

        async def answers(url: str) -> bool:
            try:
                return (await http.get(url, timeout=10)).status_code == HTTPStatus.OK
            except httpx2.TransportError:
                return False

        found = await asyncio.gather(*(answers(url) for _, url in urls))
        return frozenset(name for (name, _), ok in zip(urls, found, strict=True) if ok)

    async def call(self, service: Service, payload: dict[str, Any]) -> dict[str, Any]:
        """Gửi một việc và đợi kết quả. Làm lại vẫn ra cùng kết quả nên gửi lại được."""
        url = self._urls.get(service)
        if url is None:
            urls = [machine.url(service) for machine in await self.machines()]
            url = next((found for found in urls if found), None)
            if url is None:
                raise GpuOff(service)
            self._urls[service] = url
        http = await self._machine_http()
        try:
            async with asyncio.timeout(CALL_SECONDS):
                response = await http.post(url, json=payload)
        except (TimeoutError, httpx2.TransportError) as error:
            # Máy có thể vừa được trả hoặc thay, nên lần sau hỏi lại địa chỉ.
            self._urls.pop(service, None)
            outcome = "timeout" if isinstance(error, TimeoutError) else "network"
            raise CallError(outcome, temporary=True) from None
        status = response.status_code
        if status != HTTPStatus.OK:
            self._urls.pop(service, None)
            # 500 là chính việc này làm model lỗi, gửi lại cũng vậy.
            again = is_temporary(status) and status != HTTPStatus.INTERNAL_SERVER_ERROR
            raise CallError(f"http_{status}", temporary=again)
        try:
            result = response.json()["result"]
        except (ValueError, KeyError, TypeError):
            result = None
        if not isinstance(result, dict):
            raise CallError("bad_reply", temporary=True)
        if "error" in result:
            raise CallError("refused")
        return result


def _read[T](kind: type[T], data: Any, field: str) -> T:
    try:
        return TypeAdapter(kind).validate_python(data[field])
    except (ValueError, KeyError, TypeError):
        raise CallError("bad_reply", temporary=True) from None
