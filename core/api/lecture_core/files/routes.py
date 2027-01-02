from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from lecture_core.accounts.routes import CurrentUser
from lecture_core.db import Db
from lecture_core.errors import not_found
from lecture_core.files import kinds, service
from lecture_core.files.models import File
from lecture_core.files.storage import LocalStorage, Storage, StorageError
from lecture_core.files.upload import one_upload

router = APIRouter(tags=["files"])

# Chỉ gắn khi file nằm trên đĩa. Dùng S3 thì trình duyệt mở thẳng đường dẫn của S3.
local_router = APIRouter(tags=["files"], include_in_schema=False)


def get_storage(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


Files = Annotated[Storage, Depends(get_storage)]


class FileView(BaseModel):
    id: UUID
    media_type: str
    size: int
    # Có hạn. Hết hạn thì gọi lại GET /files/{id}.
    url: str

    @classmethod
    def of(cls, file: File, storage: Storage) -> "FileView":
        url = storage.url(file.key, file.media_type)
        return cls(id=file.id, media_type=file.media_type, size=file.size, url=url)


UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


@router.post("/files", status_code=201, openapi_extra=UPLOAD_BODY)
async def upload_file(request: Request, db: Db, user: CurrentUser, storage: Files) -> FileView:
    """Hình hoặc âm thanh để đưa lên slide. Không dùng trong 7 ngày thì bị xóa."""
    async with one_upload(request, db, kinds.IMAGES | kinds.AUDIO) as upload:
        try:
            file = await service.add_file(db, storage, user.id, upload.path, upload.media_type)
        except StorageError:
            raise service.storage_off() from None
    return FileView.of(file, storage)


@router.get("/files/{file_id}")
async def get_file(file_id: UUID, db: Db, user: CurrentUser, storage: Files) -> FileView:
    return FileView.of(await service.get_file(db, user.id, file_id), storage)


@local_router.get("/files/local/{ticket}")
async def open_local_file(ticket: str, storage: Files) -> FileResponse:
    """Không cần đăng nhập, giống đường dẫn có hạn của S3. FileResponse tự lo việc tua."""
    assert isinstance(storage, LocalStorage)
    found = storage.open_ticket(ticket)
    if found is None:
        raise not_found()
    path, media_type = found
    headers = {"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}
    return FileResponse(path, media_type=media_type, headers=headers)
