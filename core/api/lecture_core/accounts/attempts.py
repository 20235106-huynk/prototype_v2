"""Giới hạn số lần nhập sai mật khẩu (spec/core/08, mục 6)."""

import math
from datetime import UTC, datetime, timedelta
from ipaddress import IPv6Address, ip_address
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts.models import LoginAttempt
from lecture_core.errors import too_many_requests

WINDOW = timedelta(minutes=15)
PER_ACCOUNT = 10
PER_NETWORK = 50

# Hai nhóm khóa của PostgreSQL, để email và địa chỉ mạng không đụng nhau.
_ACCOUNT_LOCK, _NETWORK_LOCK = 1, 2


def network_of(host: str | None) -> str:
    """IPv6 tính theo khối /64, vì một máy thường có cả khối và đổi địa chỉ tùy ý."""
    try:
        address = ip_address(host or "")
    except ValueError:
        return "unknown"
    if isinstance(address, IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return f"{IPv6Address(int(address) >> 64 << 64)}/64"
    return str(address)


async def _retry_after(db: AsyncSession, same: ColumnElement[bool], limit: int) -> int | None:
    """Số giây phải đợi, hoặc None khi chưa chạm giới hạn."""
    now = datetime.now(UTC)
    blocking = await db.scalar(
        select(LoginAttempt.created_at)
        .where(same, LoginAttempt.created_at > now - WINDOW)
        .order_by(LoginAttempt.created_at.desc())
        .offset(limit - 1)
        .limit(1)
    )
    if blocking is None:
        return None
    return max(1, math.ceil((blocking + WINDOW - now).total_seconds()))


async def start_attempt(db: AsyncSession, email: str, network: str) -> UUID:
    """Ghi trước một lần sai rồi mới kiểm mật khẩu; đúng thì `forgive`.

    Ghi sau thì hàng trăm yêu cầu gửi cùng lúc đều lọt qua khi chưa lần nào được đếm.
    """
    for group, key in ((_ACCOUNT_LOCK, email), (_NETWORK_LOCK, network)):
        await db.execute(select(func.pg_advisory_xact_lock(group, func.hashtext(key))))
    waits = [
        await _retry_after(db, LoginAttempt.email == email, PER_ACCOUNT),
        await _retry_after(db, LoginAttempt.network == network, PER_NETWORK),
    ]
    if wait := max((w for w in waits if w is not None), default=None):
        await db.rollback()
        minutes = math.ceil(wait / 60)
        raise too_many_requests(f"Nhập sai quá nhiều lần. Bạn thử lại sau {minutes} phút.", wait)
    attempt = LoginAttempt(email=email, network=network, created_at=datetime.now(UTC))
    db.add(attempt)
    await db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < func.now() - WINDOW))
    await db.commit()
    return attempt.id


async def forgive(db: AsyncSession, attempt_id: UUID) -> None:
    await db.execute(delete(LoginAttempt).where(LoginAttempt.id == attempt_id))
