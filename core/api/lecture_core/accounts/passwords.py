"""Băm mật khẩu bằng Argon2. Mỗi lần tốn khoảng 64 MB và vài chục mili giây CPU."""

from functools import lru_cache

from anyio import CapacityLimiter, to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 10
MAX_LENGTH = 128

_hasher = PasswordHasher()


def hash_now(password: str) -> str:
    return _hasher.hash(password)


@lru_cache(maxsize=1)
def _unknown_account_hash() -> str:
    return hash_now("không tài khoản nào dùng mật khẩu này")


def _verify_now(password: str, password_hash: str | None) -> bool:
    # Email không có vẫn băm một lần, để thời gian trả lời không lộ email nào có tài khoản.
    try:
        _hasher.verify(password_hash or _unknown_account_hash(), password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


@lru_cache(maxsize=1)
def _limiter() -> CapacityLimiter:
    """Nhiều người đăng nhập cùng lúc thì xếp hàng, không chiếm hết bộ nhớ."""
    return CapacityLimiter(2)


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(hash_now, password, limiter=_limiter())


async def verify_password(password: str, password_hash: str | None) -> bool:
    return await to_thread.run_sync(_verify_now, password, password_hash, limiter=_limiter())
