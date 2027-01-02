"""Lệnh quản trị: `uv run lecture-core --help`."""

import argparse
import asyncio
import getpass
import logging
import re
import signal
import sys
from collections.abc import Awaitable, Callable
from datetime import timedelta

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.accounts import passwords, service
from lecture_core.accounts.models import Role, User
from lecture_core.compose.kinds import create_kinds
from lecture_core.config import API_PREFIX, load_settings
from lecture_core.credits.models import EntryKind
from lecture_core.credits.service import change_balance
from lecture_core.db import create_engine, create_sessions
from lecture_core.errors import ApiError
from lecture_core.files.service import sweep
from lecture_core.files.storage import create_storage
from lecture_core.gpu import commands as gpu_commands
from lecture_core.gpu.machine import IMAGE_TAG
from lecture_core.lessons.blocks import Blocks
from lecture_core.packages.registry import load_packages, read_web_packages
from lecture_core.runs.worker import Job, Worker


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


async def run_worker() -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    try:
        packages = load_packages(web=read_web_packages(settings.web_packages_file))
        kinds = create_kinds(settings, packages, Blocks.of(packages))
        sessions = create_sessions(engine)
        storage = create_storage(settings, API_PREFIX)
        jobs = [Job(timedelta(hours=1), lambda: sweep(sessions, storage))]
        await Worker(settings, sessions, kinds, jobs=jobs).run(stop)
    finally:
        await engine.dispose()


async def _find(db: AsyncSession, email: str) -> User:
    user = await db.scalar(select(User).where(User.email == service.clean_email(email)))
    if user is None:
        raise SystemExit("Không có tài khoản nào dùng email này.")
    return user


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="lecture-core")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="Đưa cơ sở dữ liệu lên bản mới nhất")
    commands.add_parser("packages", help="Xem package nào đang chạy, package nào bị tắt")
    commands.add_parser("worker", help="Chạy các việc nền")
    gpu = commands.add_parser("gpu", help="Bật, xem, tắt máy GPU. Bật là bắt đầu tốn tiền")
    gpu.add_argument("action", choices=["up", "status", "down"])
    gpu.add_argument("--tag", default=IMAGE_TAG, help="Mã commit của image muốn thử")
    gpu.add_argument("--idle-minutes", type=int, default=60, help="Không có việc thì tự trả")
    create = commands.add_parser("create-user", help="Tạo tài khoản")
    create.add_argument("--name", required=True, help="Tên hiện trên màn hình")
    create.add_argument("--admin", action="store_true", help="Cho quyền quản trị")
    reset = commands.add_parser("set-password", help="Đặt lại mật khẩu, đăng xuất mọi nơi")
    lock = commands.add_parser("lock-user", help="Khóa tài khoản, đăng xuất mọi nơi")
    unlock = commands.add_parser("unlock-user", help="Mở khóa tài khoản")
    grant = commands.add_parser("grant-credits", help="Cộng credit; số âm là trừ bớt")
    grant.add_argument("--reason", required=True, help="Ghi vào sổ")
    for item in (create, reset, lock, unlock, grant):
        item.add_argument("email")
    grant.add_argument("amount", type=int)
    for item in (create, reset):
        item.add_argument("--password-stdin", action="store_true", help="Đọc mật khẩu từ stdin")
    args = parser.parse_args(argv)

    if args.command == "migrate":
        migrate()
        return
    if args.command == "packages":
        packages = load_packages(web=read_web_packages(load_settings().web_packages_file))
        for name, package in packages.on.items():
            print(f"{name} {package.manifest.version}: đang chạy")
        for name, reason in packages.off.items():
            print(f"{name}: tắt, {reason}")
        return
    if args.command == "worker":
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        asyncio.run(run_worker())
        return
    if args.command == "gpu":
        asyncio.run(gpu_commands.run(load_settings(), args.action, args.tag, args.idle_minutes))
        return
    if args.command == "grant-credits" and args.amount == 0:
        raise SystemExit("Số credit phải khác 0.")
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
        elif args.command == "grant-credits":
            user = await _find(db, args.email)
            await change_balance(db, user.id, EntryKind.GRANT, args.amount, reason=args.reason)
            await db.commit()
        else:
            await service.set_locked(db, await _find(db, args.email), args.command == "lock-user")

    with_db(work)
    print("Xong.")
