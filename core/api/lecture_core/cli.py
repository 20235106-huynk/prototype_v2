"""Lệnh quản trị: `uv run lecture-core --help`."""

import argparse
import asyncio
import getpass
import re
import sys
from collections.abc import Awaitable, Callable

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts import passwords, service
from lecture_core.accounts.models import Role, User
from lecture_core.config import load_settings
from lecture_core.db import create_engine, create_sessions
from lecture_core.errors import ApiError


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", "lecture_core:migrations")
    command.upgrade(config, "head")


def read_password(from_stdin: bool) -> str:
    """Không nhận mật khẩu trên dòng lệnh, vì nó nằm lại trong lịch sử và danh sách tiến trình."""
    if from_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Mật khẩu: ")
        if getpass.getpass("Nhập lại: ") != password:
            raise SystemExit("Hai lần nhập không giống nhau.")
    if not passwords.MIN_LENGTH <= len(password) <= passwords.MAX_LENGTH:
        raise SystemExit(
            f"Mật khẩu phải dài từ {passwords.MIN_LENGTH} đến {passwords.MAX_LENGTH} ký tự."
        )
    return password


def with_db(work: Callable[[AsyncSession], Awaitable[None]]) -> None:
    async def run() -> None:
        engine = create_engine(load_settings().database_url)
        try:
            async with create_sessions(engine)() as db:
                await work(db)
        finally:
            await engine.dispose()

    try:
        asyncio.run(run())
    except ApiError as error:
        raise SystemExit(error.message) from None


async def _find(db: AsyncSession, email: str) -> User:
    user = await db.scalar(select(User).where(User.email == service.clean_email(email)))
    if user is None:
        raise SystemExit("Không có tài khoản nào dùng email này.")
    return user


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="lecture-core")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="Đưa cơ sở dữ liệu lên bản mới nhất")
    create = commands.add_parser("create-user", help="Tạo tài khoản")
    create.add_argument("--name", required=True, help="Tên hiện trên màn hình")
    create.add_argument("--admin", action="store_true", help="Cho quyền quản trị")
    reset = commands.add_parser("set-password", help="Đặt lại mật khẩu, đăng xuất mọi nơi")
    lock = commands.add_parser("lock-user", help="Khóa tài khoản, đăng xuất mọi nơi")
    unlock = commands.add_parser("unlock-user", help="Mở khóa tài khoản")
    for item in (create, reset, lock, unlock):
        item.add_argument("email")
    for item in (create, reset):
        item.add_argument("--password-stdin", action="store_true", help="Đọc mật khẩu từ stdin")
    args = parser.parse_args(argv)

    if args.command == "migrate":
        migrate()
        return
    if args.command == "create-user" and not re.fullmatch(
        r"[^@\s]{1,64}@[^@\s]{1,180}", args.email.strip()
    ):
        raise SystemExit("Email chưa đúng.")
    password = read_password(args.password_stdin) if "password_stdin" in args else ""

    async def work(db: AsyncSession) -> None:
        if args.command == "create-user":
            role = Role.ADMIN if args.admin else Role.TEACHER
            await service.create_user(db, args.email, args.name, password, role)
        elif args.command == "set-password":
            await service.set_password(db, await _find(db, args.email), password)
        else:
            await service.set_locked(db, await _find(db, args.email), args.command == "lock-user")

    with_db(work)
    print("Xong.")
