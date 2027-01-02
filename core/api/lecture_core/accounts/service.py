import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts import attempts
from lecture_core.accounts.models import LoginSession, Role, User
from lecture_core.accounts.passwords import hash_password, verify_password
from lecture_core.errors import ApiError


def clean_email(email: str) -> str:
    return email.strip().lower()


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def wrong_credentials() -> ApiError:
    return ApiError(401, "wrong_credentials", "Email hoặc mật khẩu chưa đúng.")


async def _lock_user(db: AsyncSession, user: User) -> User:
    """Khóa dòng người dùng và đọc lại bản mới nhất."""
    query = select(User).where(User.id == user.id).with_for_update(key_share=True)
    fresh = await db.scalar(query.execution_options(populate_existing=True))
    if fresh is None:
        raise wrong_credentials()
    return fresh


async def log_in(
    db: AsyncSession, email: str, password: str, network: str, days: int
) -> tuple[User, str]:
    """Trả người dùng và mã phiên để đặt vào cookie."""
    email = clean_email(email)
    attempt = await attempts.start_attempt(db, email, network)
    user = await db.scalar(select(User).where(User.email == email))
    checked_hash = user.password_hash if user else None
    await db.commit()  # không giữ kết nối trong lúc băm
    if not await verify_password(password, checked_hash) or user is None:
        raise wrong_credentials()

    user = await _lock_user(db, user)
    if user.password_hash != checked_hash:
        # Mật khẩu vừa bị đổi trong lúc đang kiểm: không được mở phiên bằng mật khẩu cũ.
        raise wrong_credentials()
    await attempts.forgive(db, attempt)
    if user.is_locked:
        await db.commit()
        message = "Tài khoản đang bị khóa. Bạn liên hệ quản trị viên."
        raise ApiError(403, "account_locked", message)
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(days=days)
    db.add(LoginSession(token_hash=_token_hash(token), user_id=user.id, expires_at=expires_at))
    await db.execute(
        delete(LoginSession).where(
            LoginSession.user_id == user.id, LoginSession.expires_at < func.now()
        )
    )
    await db.commit()
    return user, token


async def find_user(db: AsyncSession, token: str) -> User | None:
    return await db.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_hash == _token_hash(token),
            LoginSession.expires_at > func.now(),
            User.is_locked.is_(False),
        )
    )


async def log_out(db: AsyncSession, token: str) -> None:
    await db.execute(delete(LoginSession).where(LoginSession.token_hash == _token_hash(token)))
    await db.commit()


async def _end_sessions(db: AsyncSession, user: User) -> None:
    await db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))


async def change_password(
    db: AsyncSession, user: User, current: str, new: str, network: str
) -> None:
    """Đổi mật khẩu và đăng xuất ở mọi nơi, kể cả phiên đang dùng."""
    # Đếm chung với đăng nhập, để người mượn được máy không dò được mật khẩu ở đây.
    attempt = await attempts.start_attempt(db, user.email, network)
    checked_hash = user.password_hash
    if not await verify_password(current, checked_hash):
        raise ApiError(422, "wrong_password", "Mật khẩu hiện tại chưa đúng.")
    new_hash = await hash_password(new)
    user = await _lock_user(db, user)
    if user.password_hash != checked_hash:
        raise ApiError(422, "wrong_password", "Mật khẩu hiện tại chưa đúng.")
    user.password_hash = new_hash
    await attempts.forgive(db, attempt)
    await _end_sessions(db, user)
    await db.commit()


# Các hàm dưới đây dành cho lệnh quản trị.


async def create_user(
    db: AsyncSession, email: str, name: str, password: str, role: Role = Role.TEACHER
) -> User:
    user = User(
        email=clean_email(email),
        name=name.strip(),
        password_hash=await hash_password(password),
        role=role,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if "uq_users_email" not in str(error):
            raise
        raise ApiError(409, "in_use", "Email này đã có tài khoản.") from None
    return user


async def set_password(db: AsyncSession, user: User, password: str) -> None:
    new_hash = await hash_password(password)
    user = await _lock_user(db, user)
    user.password_hash = new_hash
    await _end_sessions(db, user)
    await db.commit()


async def set_locked(db: AsyncSession, user: User, locked: bool) -> None:
    user = await _lock_user(db, user)
    user.is_locked = locked
    if locked:
        await _end_sessions(db, user)
    await db.commit()
