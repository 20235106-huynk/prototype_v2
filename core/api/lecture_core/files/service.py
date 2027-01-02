"""Ghi file, ghi chỗ đang dùng, và dọn file không ai dùng."""

import hashlib
import logging
from collections.abc import Collection, Iterable
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from anyio import to_thread
from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lecture_core.errors import ApiError, not_found
from lecture_core.files.models import File, FileRef
from lecture_core.files.storage import Storage, StorageError

log = logging.getLogger(__name__)

# Khoảng chờ để hoàn tác không mất hình.
KEEP_UNUSED = timedelta(days=7)
SWEEP_BATCH = 200


def storage_off() -> ApiError:
    message = "Kho file đang bảo trì. Bạn thử lại sau ít phút."
    return ApiError(503, "service_off", message, {"service": "storage"})


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


async def add_file(
    db: AsyncSession, storage: Storage, user_id: UUID, source: Path, media_type: str
) -> File:
    """Lưu một file mới. Hàm này tự commit.

    Ghi dòng trước rồi mới gửi vào kho: hỏng giữa chừng thì dòng đó được bộ dọn xóa sau, không có
    file nào nằm trong kho mà không ai biết.
    """
    file = File(
        id=uuid4(),
        user_id=user_id,
        key=f"{user_id}/{uuid4()}",
        media_type=media_type,
        size=source.stat().st_size,
        sha256=await to_thread.run_sync(_digest, source),
    )
    db.add(file)
    await db.commit()
    await storage.save(file.key, source, media_type)
    return file


async def get_file(db: AsyncSession, user_id: UUID, file_id: UUID) -> File:
    file = await db.get(File, file_id)
    if file is None or file.user_id != user_id:
        raise not_found()
    return file


async def set_refs(
    db: AsyncSession, user_id: UUID, holder: str, holder_id: UUID, file_ids: Iterable[UUID]
) -> None:
    """Ghi lại toàn bộ file mà một chỗ đang dùng, trong giao dịch của nơi gọi.

    Xóa chỗ đó thì gọi với danh sách rỗng. Có file không phải của người dùng thì từ chối.
    Thứ tự khóa: bài → lần chạy → file → người dùng.
    """
    wanted = set(file_ids)
    here = FileRef.holder == holder, FileRef.holder_id == holder_id
    current = set(await db.scalars(select(FileRef.file_id).where(*here)))
    added, removed = wanted - current, current - wanted
    if not added and not removed:
        return
    # Khóa theo thứ tự mã, để hai bài dùng chung nhiều file không khóa chéo nhau.
    locked = await db.execute(
        select(File.id, File.user_id)
        .where(File.id.in_(added | removed))
        .order_by(File.id)
        .with_for_update(key_share=True)
    )
    owners = {file_id: owner for file_id, owner in locked}
    if missing := [str(item) for item in sorted(added) if owners.get(item) != user_id]:
        message = "Có hình hoặc âm thanh không còn nữa. Bạn thêm lại rồi lưu."
        raise ApiError(422, "invalid_input", message, {"files": missing})
    db.add_all(FileRef(file_id=item, holder=holder, holder_id=holder_id) for item in added)
    await db.flush()
    await db.execute(delete(FileRef).where(*here, FileRef.file_id.in_(removed)))
    await _mark_used(db, added)
    await db.execute(
        update(File)
        .where(File.id.in_(removed), ~exists().where(FileRef.file_id == File.id))
        .values(unused_since=func.clock_timestamp())
        .execution_options(synchronize_session=False)
    )


async def _mark_used(db: AsyncSession, file_ids: Collection[UUID]) -> None:
    await db.execute(
        update(File)
        .where(File.id.in_(file_ids))
        .values(unused_since=None)
        .execution_options(synchronize_session=False)
    )


async def sweep(sessions: async_sessionmaker[AsyncSession], storage: Storage) -> int:
    """Xóa file không ai dùng quá 7 ngày. Trả số file đã xóa."""
    old = File.unused_since < func.clock_timestamp() - KEEP_UNUSED
    unused = ~exists().where(FileRef.file_id == File.id)
    async with sessions() as db:
        found = select(File.id).where(old, unused).order_by(File.unused_since).limit(SWEEP_BATCH)
        candidates = (await db.scalars(found)).all()
    done = 0
    for file_id in candidates:
        async with sessions.begin() as db:
            # Khóa rồi kiểm lại: có bài vừa dùng lại file này thì thôi.
            query = select(File.key).where(File.id == file_id, old)
            key = await db.scalar(query.with_for_update(skip_locked=True))
            if key is None or not await db.scalar(
                select(~exists().where(FileRef.file_id == file_id))
            ):
                continue
            await db.execute(delete(File).where(File.id == file_id))
        try:
            await storage.delete(key)
        except StorageError as error:
            log.error("Đã bỏ dòng nhưng chưa xóa được file %s trong kho: %s", key, error)
        done += 1
    return done
