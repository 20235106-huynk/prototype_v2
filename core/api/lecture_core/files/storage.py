"""Nơi chứa file: kho S3 ở máy chủ thật, thư mục trên đĩa khi phát triển và chạy test."""

import base64
import hashlib
import hmac
import json
import secrets
import shutil
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any

import boto3
from anyio import to_thread
from boto3.exceptions import Boto3Error
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from lecture_core.config import Settings


class StorageError(Exception):
    """Kho đang hỏng hoặc không tới được."""


class Storage(ABC):
    @abstractmethod
    async def save(self, key: str, source: Path, media_type: str) -> None: ...

    @abstractmethod
    async def load(self, key: str, target: Path) -> None:
        """Chép file trong kho ra đĩa. Không có file thì ném StorageError."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """File không có sẵn thì coi như đã xóa."""

    @abstractmethod
    def url(self, key: str, media_type: str) -> str:
        """Đường dẫn có hạn. Không thu hồi được: ai có cũng mở được tới khi hết hạn."""

    @abstractmethod
    async def check(self) -> None:
        """Ném StorageError khi kho không dùng được."""


class S3Storage(Storage):
    def __init__(self, settings: Settings) -> None:
        assert settings.s3_secret_key
        self._bucket = settings.s3_bucket
        self._url_seconds = settings.file_url_seconds
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            region_name=settings.s3_region,
            config=Config(
                signature_version="s3v4",
                # Mặc định chờ 60 giây và thử 5 lần, quá lâu khi giáo viên đang đợi.
                connect_timeout=5,
                read_timeout=30,
                retries={"mode": "standard", "total_max_attempts": 3},
                # Kho tương thích S3 có thể chưa hiểu mã kiểm mới mà boto3 tự thêm.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    async def _call(self, work: Callable[[], Any]) -> None:
        # boto3 chạy đồng bộ; client dùng chung giữa các luồng được.
        try:
            await to_thread.run_sync(work)
        except (Boto3Error, BotoCoreError, ClientError) as error:
            raise StorageError(type(error).__name__) from error

    async def save(self, key: str, source: Path, media_type: str) -> None:
        extra = {"ContentType": media_type}
        await self._call(
            lambda: self._client.upload_file(str(source), self._bucket, key, ExtraArgs=extra)
        )

    async def load(self, key: str, target: Path) -> None:
        await self._call(lambda: self._client.download_file(self._bucket, key, str(target)))

    async def delete(self, key: str) -> None:
        await self._call(lambda: self._client.delete_object(Bucket=self._bucket, Key=key))

    def url(self, key: str, media_type: str) -> str:
        # Ký ngay trong tiến trình, không gọi mạng.
        what = {"Bucket": self._bucket, "Key": key, "ResponseContentType": media_type}
        signed: str = self._client.generate_presigned_url(
            "get_object", Params=what, ExpiresIn=self._url_seconds
        )
        return signed

    async def check(self) -> None:
        await self._call(lambda: self._client.head_bucket(Bucket=self._bucket))


class LocalStorage(Storage):
    """Đường dẫn có hạn trỏ về `GET /files/local/{ticket}` của chính máy chủ."""

    def __init__(self, folder: Path, url_seconds: int, url_prefix: str) -> None:
        self._folder = folder.resolve()
        self._url_seconds = url_seconds
        self._url_prefix = url_prefix
        self._folder.mkdir(parents=True, exist_ok=True)
        # Khóa ký nằm trong thư mục, để `api` và `worker` hiểu vé của nhau.
        secret = self._folder / ".secret"
        try:
            with secret.open("x") as file:
                file.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        self._secret = secret.read_bytes()

    def _path(self, key: str) -> Path:
        path = (self._folder / key).resolve()
        if not path.is_relative_to(self._folder) or path.name.startswith("."):
            raise StorageError("khóa nằm ngoài kho")
        return path

    async def _call(self, work: Callable[[], object]) -> None:
        try:
            await to_thread.run_sync(work)
        except OSError as error:
            raise StorageError(type(error).__name__) from error

    async def save(self, key: str, source: Path, media_type: str) -> None:
        path = self._path(key)

        def copy() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, path)

        await self._call(copy)

    async def load(self, key: str, target: Path) -> None:
        path = self._path(key)
        await self._call(lambda: shutil.copyfile(path, target))

    async def delete(self, key: str) -> None:
        path = self._path(key)
        await self._call(lambda: path.unlink(missing_ok=True))

    def _sign(self, body: bytes) -> str:
        return hmac.new(self._secret, body, hashlib.sha256).hexdigest()

    def url(self, key: str, media_type: str) -> str:
        expires = int(time.time()) + self._url_seconds
        body = base64.urlsafe_b64encode(json.dumps([key, media_type, expires]).encode())
        return f"{self._url_prefix}/files/local/{body.decode()}.{self._sign(body)}"

    def open_ticket(self, ticket: str) -> tuple[Path, str] | None:
        """File và loại của nó, hoặc None khi vé sai, hết hạn hay file đã bị xóa."""
        body, _, signature = ticket.partition(".")
        if not hmac.compare_digest(self._sign(body.encode()).encode(), signature.encode()):
            return None
        key, media_type, expires = json.loads(base64.urlsafe_b64decode(body))
        path = self._path(key)
        if expires < time.time() or not path.is_file():
            return None
        return path, media_type

    async def check(self) -> None:
        if not self._folder.is_dir():
            raise StorageError("không thấy thư mục chứa file")


def create_storage(settings: Settings, url_prefix: str) -> Storage:
    if settings.s3_bucket:
        return S3Storage(settings)
    return LocalStorage(settings.local_files, settings.file_url_seconds, url_prefix)
