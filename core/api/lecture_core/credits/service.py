"""Mọi hàm ở đây chạy trong giao dịch của nơi gọi, và không tự commit."""

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts.models import User
from lecture_core.config import Price
from lecture_core.credits.models import CreditEntry, EntryKind, QuotaUse
from lecture_core.errors import ApiError

VIETNAM = timezone(timedelta(hours=7))


def today() -> date:
    return datetime.now(VIETNAM).date()


async def lock_user(db: AsyncSession, user_id: UUID) -> User:
    query = select(User).where(User.id == user_id).with_for_update(key_share=True)
    return (await db.scalars(query.execution_options(populate_existing=True))).one()


async def change_balance(
    db: AsyncSession,
    user_id: UUID,
    kind: EntryKind,
    amount: int,
    *,
    run_id: UUID | None = None,
    granted_by: UUID | None = None,
    reason: str | None = None,
) -> None:
    """Chỗ duy nhất được đổi số dư."""
    user = await lock_user(db, user_id)
    if user.credit_balance + amount < 0:
        details = {"needed": -amount, "balance": user.credit_balance}
        message = f"Việc này cần {-amount} credit, bạn còn {user.credit_balance}."
        raise ApiError(402, "not_enough_credit", message, details)
    user.credit_balance += amount
    db.add(
        CreditEntry(
            user_id=user_id,
            kind=kind,
            amount=amount,
            balance_after=user.credit_balance,
            run_id=run_id,
            granted_by=granted_by,
            reason=reason,
            # now() là giờ mở giao dịch, có thể sớm hơn dòng trước khi phải đợi khóa.
            created_at=func.clock_timestamp(),
        )
    )
    await db.flush()


async def free_uses_left(
    db: AsyncSession, user_id: UUID, kind: str, price: Price, day: date
) -> int:
    if not price.free_per_day:
        return 0
    used = await db.scalar(
        select(func.count())
        .select_from(QuotaUse)
        .where(QuotaUse.user_id == user_id, QuotaUse.kind == kind, QuotaUse.day == day)
    )
    return max(0, price.free_per_day - (used or 0))


async def charge_run(
    db: AsyncSession, user_id: UUID, run_id: UUID, kind: str, cost: int, free_day: date | None
) -> None:
    """`free_day`: ngày của lượt miễn phí được dùng, hoặc None khi phải trả credit."""
    if free_day:
        db.add(QuotaUse(user_id=user_id, kind=kind, day=free_day, run_id=run_id))
    elif cost:
        await change_balance(db, user_id, EntryKind.CHARGE, -cost, run_id=run_id)


async def refund_run(db: AsyncSession, user_id: UUID, run_id: UUID, amount: int) -> None:
    """Hoàn đủ: trả credit đã trừ và trả lượt miễn phí đã dùng."""
    if amount:
        await change_balance(db, user_id, EntryKind.REFUND, amount, run_id=run_id)
    await db.execute(delete(QuotaUse).where(QuotaUse.run_id == run_id))


async def wrong_balances(db: AsyncSession) -> list[tuple[UUID, int, int]]:
    """Người có số dư khác tổng sổ: mã, số dư, tổng sổ. Một câu lệnh nên không lệch do đang ghi."""
    total = func.coalesce(
        select(func.sum(CreditEntry.amount))
        .where(CreditEntry.user_id == User.id)
        .correlate(User)
        .scalar_subquery(),
        0,
    )
    rows = await db.execute(
        select(User.id, User.credit_balance, total).where(User.credit_balance != total)
    )
    return [(user_id, balance, int(booked)) for user_id, balance, booked in rows]
