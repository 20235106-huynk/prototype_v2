"""Nhận file từ trình duyệt."""

import tempfile
from collections.abc import AsyncIterator, Collection
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from anyio import to_thread
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile

from lecture_core.errors import ApiError, file_too_large
from lecture_core.files import kinds

MAX_BYTES = 25 * 1024 * 1024

NAMES = {
    kinds.PDF: "PDF",
    kinds.DOCX: "DOCX",
    kinds.PPTX: "PPTX",
    kinds.TEXT: "TXT, MD",
    kinds.PNG: "PNG",
    kinds.JPEG: "JPEG",
    kinds.WEBP: "WebP",
    kinds.MP3: "MP3",
    kinds.WAV: "WAV",
    kinds.M4A: "M4A",
}


@dataclass(frozen=True)
class Upload:
    path: Path
    media_type: str
    name: str


@asynccontextmanager
async def one_upload(
    request: Request, db: AsyncSession, allowed: Collection[str]
) -> AsyncIterator[Upload]:
    """Đọc một file ở ô `file`, kiểm dung lượng và loại. File tạm bị xóa khi ra khỏi khối.

    Gọi sau khi đã kiểm đăng nhập, nên người lạ không bắt máy chủ nhận file được.
    """
    # Mạng chậm có thể tải mất vài phút: trả kết nối cơ sở dữ liệu lại trước khi đọc.
    await db.commit()
    async with request.form(max_files=1, max_fields=1) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            message = "Chưa có file nào được gửi lên."
            fields = [{"at": ["body", "file"], "type": "missing"}]
            raise ApiError(422, "invalid_input", message, {"fields": fields})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "upload"
            size = await to_thread.run_sync(_copy, file, path)
            if size > MAX_BYTES:
                raise file_too_large()
            media_type = await to_thread.run_sync(kinds.detect, path)
            if media_type is None or media_type not in allowed:
                names = ", ".join(name for kind, name in NAMES.items() if kind in allowed)
                message = f"Không đọc được file này. Hệ thống nhận: {names}."
                raise ApiError(422, "unreadable_file", message)
            yield Upload(path, media_type, file.filename or "")


def _copy(file: UploadFile, path: Path) -> int:
    with path.open("wb") as target:
        while chunk := file.file.read(1 << 20):
            target.write(chunk)
        return target.tell()
