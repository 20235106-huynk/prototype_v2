"""Mười hai tình huống đã thử ở trials/queue, và các quy tắc ở spec/core/05."""

import asyncio
import random
import signal
import subprocess
import sys
import time
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from fastapi import FastAPI
from lecture_core.accounts.models import User
from lecture_core.config import Settings
from lecture_core.credits.models import CreditEntry, EntryKind, QuotaUse
from lecture_core.credits.service import change_balance, wrong_balances
from lecture_core.errors import ApiError
from lecture_core.lessons.models import Lesson
from lecture_core.runs import service
from lecture_core.runs.kinds import RunKinds, RunResult
from lecture_core.runs.models import Run, RunStatus
from lecture_core.runs.worker import Job, Worker
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from tests import fake
from tests.conftest import PASSWORD, NewUser

pytestmark = pytest.mark.anyio

type Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture
async def sessions(clean_db: Settings) -> AsyncIterator[Sessions]:
    """Đủ kết nối cho các test gửi nhiều yêu cầu cùng lúc. Xong mỗi test thì so sổ."""
    engine = create_async_engine(clean_db.database_url, pool_size=20)
    made = async_sessionmaker(engine, expire_on_commit=False)
    yield made
    async with made() as db:
        assert await wrong_balances(db) == []
    await engine.dispose()


@pytest.fixture
def start_worker(clean_db: Settings) -> Iterator[Callable[[], subprocess.Popen[bytes]]]:
    started: list[subprocess.Popen[bytes]] = []

    def start() -> subprocess.Popen[bytes]:
        started.append(subprocess.Popen([sys.executable, "-m", "tests.fake"]))
        return started[-1]

    yield start
    for process in started:
        process.kill()
        process.wait()


async def seed(
    sessions: Sessions, users: int = 1, lessons: int = 1, balance: int = 1000
) -> list[Lesson]:
    made = []
    async with sessions.begin() as db:
        for _ in range(users):
            user = User(id=uuid4(), email=f"{uuid4()}@example.com", name="", password_hash="")
            db.add(user)
            await db.flush()
            await change_balance(db, user.id, EntryKind.GRANT, balance)
            made += [Lesson(id=uuid4(), user_id=user.id, title="Bài") for _ in range(lessons)]
        db.add_all(made)
    return made


async def open_run(
    sessions: Sessions,
    lesson: Lesson,
    kind: str = "write",
    *,
    expected: int = 10,
    request: UUID | None = None,
    **data: Any,
) -> Run:
    chosen = fake.KINDS[kind]
    async with sessions.begin() as db:
        return await service.open_run(
            db,
            lesson.user_id,
            lesson.id,
            chosen,
            fake.Input(**data),
            expected,
            request or uuid4(),
        )


async def claim(sessions: Sessions) -> Run | None:
    async with sessions.begin() as db:
        return await service.claim(db, list(fake.KINDS))


async def must_claim(sessions: Sessions) -> Run:
    run = await claim(sessions)
    assert run
    return run


async def finish(sessions: Sessions, run: Run, slide: str = "all") -> bool:
    result = RunResult(data={"slide": slide, "fail": ""})
    async with sessions.begin() as db:
        return await service.finish(db, fake.KINDS[run.kind], run.id, run.lease, result)


async def cancel(sessions: Sessions, run: Run) -> Run:
    async with sessions.begin() as db:
        return await service.cancel(db, run.user_id, run.id)


async def reload(sessions: Sessions, run: Run) -> Run:
    async with sessions() as db:
        return await db.get_one(Run, run.id)


async def deck(sessions: Sessions, run: Run) -> dict[str, Any] | None:
    async with sessions() as db:
        return (await db.get_one(Lesson, run.lesson_id)).deck


async def entries(sessions: Sessions, run: Run) -> dict[str, int]:
    async with sessions() as db:
        rows = await db.execute(
            select(CreditEntry.kind, CreditEntry.amount).where(CreditEntry.run_id == run.id)
        )
        return {kind: amount for kind, amount in rows}


async def balance(sessions: Sessions, lesson: Lesson) -> int:
    async with sessions() as db:
        return (await db.get_one(User, lesson.user_id)).credit_balance


async def until(check: Callable[[], Awaitable[bool]], seconds: float = 15) -> None:
    end = time.monotonic() + seconds
    while not await check():
        assert time.monotonic() < end, "hết giờ chờ"
        await asyncio.sleep(0.05)


async def until_status(sessions: Sessions, run: Run, *statuses: RunStatus) -> Run:
    async def reached() -> bool:
        return (await reload(sessions, run)).status in statuses

    await until(reached)
    return await reload(sessions, run)


async def outcome(job: Awaitable[Run]) -> Run | str:
    try:
        return await job
    except ApiError as error:
        return error.code


def worker(sessions: Sessions, settings: Settings) -> Worker:
    return Worker(settings, sessions, fake.KINDS, fake.TIMING)


# --- Mười hai tình huống ---


async def test_bon_worker_khong_nhan_trung_viec(
    sessions: Sessions, start_worker: Callable[[], subprocess.Popen[bytes]]
) -> None:
    lessons = await seed(sessions, users=20, lessons=10)
    for lesson in lessons:
        await open_run(sessions, lesson)
    for _ in range(4):
        start_worker()

    async def done() -> bool:
        async with sessions() as db:
            left = select(func.count()).where(Run.status != RunStatus.COMPLETED)
            return await db.scalar(left.select_from(Run)) == 0

    await until(done, 30)
    async with sessions() as db:
        again = await db.scalars(select(Run).where(Run.lease != 1))
        assert [(run.lease, run.retries, run.message) for run in again] == []
        assert all(lesson.deck == {"all": 1} for lesson in await db.scalars(select(Lesson)))


async def test_worker_chet_mot_lan_thi_duoc_thu_lai(
    sessions: Sessions, start_worker: Callable[[], subprocess.Popen[bytes]]
) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, seconds=1)
    first = start_worker()
    await until_status(sessions, run, RunStatus.RUNNING)
    first.kill()
    start_worker()
    run = await until_status(sessions, run, RunStatus.COMPLETED)
    assert (run.retries, run.lease, run.refunded) == (1, 2, 0)
    assert await deck(sessions, run) == {"all": 1}
    assert await entries(sessions, run) == {"charge": -10}


async def test_mat_nhip_hai_lan_nhieu_bo_thu_hoi_thi_hoan_mot_lan(
    sessions: Sessions, clean_db: Settings
) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson)
    for _ in range(2):

        async def claimed() -> bool:
            return await claim(sessions) is not None

        await until(claimed)
        async with sessions.begin() as db:
            old = func.now() - timedelta(hours=1)
            await db.execute(update(Run).values(heartbeat_at=old))
        await asyncio.gather(*(worker(sessions, clean_db).reap() for _ in range(5)))
    run = await reload(sessions, run)
    assert (run.status, run.retries, run.refunded) == ("failed", 1, 10)
    assert run.error_code == "internal_error"
    assert await entries(sessions, run) == {"charge": -10, "refund": 10}
    assert await deck(sessions, run) is None


async def test_worker_treo_roi_tinh_lai_khong_ghi_duoc(
    sessions: Sessions, start_worker: Callable[[], subprocess.Popen[bytes]]
) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, seconds=1)
    frozen = start_worker()
    await until_status(sessions, run, RunStatus.RUNNING)
    frozen.send_signal(signal.SIGSTOP)
    start_worker()
    await until_status(sessions, run, RunStatus.COMPLETED)
    frozen.send_signal(signal.SIGCONT)
    await asyncio.sleep(1.5)
    assert frozen.poll() is None
    assert (await reload(sessions, run)).lease == 2
    assert await deck(sessions, run) == {"all": 1}


async def test_nang_cap_khong_mat_luot_thu(sessions: Sessions) -> None:
    [lesson] = await seed(sessions)
    await open_run(sessions, lesson)
    old = await must_claim(sessions)
    async with sessions.begin() as db:
        await service.give_back(db, old.id, old.lease)
    new = await must_claim(sessions)
    assert (new.id, new.retries, new.lease) == (old.id, 0, 2)
    assert not await finish(sessions, old)
    assert await finish(sessions, new)


async def test_hai_muoi_yeu_cau_cung_luc(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=3)
    got = await asyncio.gather(*(outcome(open_run(sessions, lessons[0])) for _ in range(20)))
    assert got.count("run_active") == 19
    same = uuid4()
    runs = await asyncio.gather(*(open_run(sessions, lessons[1], request=same) for _ in range(20)))
    assert len({run.id for run in runs}) == 1
    assert await balance(sessions, lessons[0]) == 980
    assert await outcome(open_run(sessions, lessons[2], request=same)) == "request_reused"


async def test_cung_ma_gui_cho_nhieu_bai_cung_luc(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=10)
    same = uuid4()
    got = await asyncio.gather(
        *(outcome(open_run(sessions, lesson, request=same)) for lesson in lessons)
    )
    assert got.count("request_reused") == 9
    assert await balance(sessions, lessons[0]) == 990


async def test_luot_mien_phi_cuoi(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=15)
    got = await asyncio.gather(
        *(outcome(open_run(sessions, lesson, "free", expected=0)) for lesson in lessons)
    )
    assert got.count("cost_changed") == 14
    assert await balance(sessions, lessons[0]) == 1000
    [run] = [item for item in got if isinstance(item, Run)]
    # Dừng khi chưa bắt đầu thì được trả lại lượt.
    await cancel(sessions, run)
    again = await open_run(sessions, lessons[0], "free", expected=0)
    assert again.cost == 0
    # Hết lượt thì mất credit; xóa bài không trả lại lượt đã dùng.
    async with sessions.begin() as db:
        await db.delete(await db.get_one(Lesson, lessons[0].id))
    assert (await open_run(sessions, lessons[1], "free", expected=1)).cost == 1


async def test_so_du_chi_du_hai_viec(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=15, balance=25)
    got = await asyncio.gather(*(outcome(open_run(sessions, lesson)) for lesson in lessons))
    assert got.count("not_enough_credit") == 13
    assert await balance(sessions, lessons[0]) == 5


async def test_dung_dung_luc_ket_thuc(sessions: Sessions) -> None:
    seen: Counter[str] = Counter()

    async def race(lesson: Lesson) -> None:
        run = await open_run(sessions, lesson)

        async def work() -> bool:
            await asyncio.sleep(random.random() * 0.005)
            async with sessions.begin() as db:
                started = await db.scalar(
                    update(Run)
                    .where(Run.id == run.id, Run.status == RunStatus.QUEUED)
                    .values(status=RunStatus.RUNNING, lease=1, heartbeat_at=func.now())
                    .returning(Run)
                )
            return started is not None and await finish(sessions, started)

        async def halt() -> None:
            await asyncio.sleep(random.random() * 0.015)
            await cancel(sessions, run)

        wrote, _ = await asyncio.gather(work(), halt())
        after = await reload(sessions, run)
        assert wrote == (after.status == RunStatus.COMPLETED)
        assert wrote == (await deck(sessions, run) is not None)
        never_ran = after.status == RunStatus.CANCELLED and after.lease == 0
        assert after.refunded == (10 if never_ran else 0)
        assert ("refund" in await entries(sessions, run)) == never_ran
        seen["completed" if wrote else "before" if never_ran else "during"] += 1

    lessons = await seed(sessions, users=20, lessons=15)
    for start in range(0, len(lessons), 6):
        await asyncio.gather(*(race(lesson) for lesson in lessons[start : start + 6]))
    assert set(seen) == {"completed", "before", "during"}, seen


async def test_luu_slide_cung_luc_ai_ghi_slide_khac(sessions: Sessions) -> None:
    for lesson in await seed(sessions, users=5):
        for _ in range(15):
            await open_run(sessions, lesson, slide="s2")
            run = await must_claim(sessions)

            async def save(lesson_id: UUID = lesson.id) -> None:
                async with sessions.begin() as db:
                    query = select(Lesson).where(Lesson.id == lesson_id)
                    mine = (await db.scalars(query.with_for_update(key_share=True))).one()
                    await asyncio.sleep(0)
                    mine.deck = {**(mine.deck or {}), "s1": (mine.deck or {}).get("s1", 0) + 1}

            await asyncio.gather(save(), finish(sessions, run, "s2"))
        assert await deck(sessions, run) == {"s1": 15, "s2": 15}


async def test_tron_lan_moi_thao_tac_khong_khoa_cheo(
    sessions: Sessions, clean_db: Settings
) -> None:
    lessons = await seed(sessions, users=40, lessons=1, balance=100_000)
    reaper = worker(sessions, clean_db)
    done: Counter[str] = Counter()
    end = time.monotonic() + 6

    async def act() -> None:
        action = random.choice(["open", "open", "work", "cancel", "reap"])
        lesson = random.choice(lessons)
        if action == "open":
            got = await outcome(open_run(sessions, lesson))
            action = got if isinstance(got, str) else action
        elif action == "work":
            if run := await claim(sessions):
                await finish(sessions, run)
        elif action == "cancel":
            async with sessions() as db:
                active = select(Run).where(Run.status.in_(["queued", "running"]))
                target = await db.scalar(active.order_by(func.random()).limit(1))
            if target:
                await cancel(sessions, target)
        else:
            async with sessions.begin() as db:
                old = func.now() - timedelta(hours=1)
                one = select(Run.id).where(Run.status == "running").limit(1)
                await db.execute(
                    update(Run)
                    .where(Run.id == one.with_for_update(skip_locked=True).scalar_subquery())
                    .values(heartbeat_at=old)
                )
            await reaper.reap()
        done[action] += 1

    async def loop() -> None:
        while time.monotonic() < end:
            try:
                await act()
            except OperationalError as error:
                assert not isinstance(error.orig, psycopg.errors.DeadlockDetected), "khóa chéo"
                raise

    await asyncio.gather(*(loop() for _ in range(16)))
    assert min(done[name] for name in ("open", "work", "cancel", "reap")) > 50, done


async def test_thong_bao_toi_du(sessions: Sessions, clean_db: Settings) -> None:
    lessons = await seed(sessions, users=10, lessons=10)
    dsn = clean_db.database_url.replace("postgresql+psycopg", "postgresql")
    async with await psycopg.AsyncConnection.connect(dsn, autocommit=True) as listener:
        await listener.execute(f"LISTEN {service.CHANGED_CHANNEL}")
        opened = {f"{lesson.id} {(await open_run(sessions, lesson)).id}" for lesson in lessons}
        heard = {note.payload async for note in listener.notifies(timeout=5, stop_after=100)}
    assert heard == opened


# --- Worker ---


async def run_once(sessions: Sessions, settings: Settings, run: Run) -> Run:
    """Chạy worker tới khi việc kết thúc, rồi tắt như lúc nâng cấp."""
    stop = asyncio.Event()
    task = asyncio.create_task(worker(sessions, settings).run(stop))
    done = RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED
    run = await until_status(sessions, run, *done)
    stop.set()
    await task
    return run


async def test_loi_tam_thoi_thu_lai_va_dung_lai_phan_da_lam(
    sessions: Sessions, clean_db: Settings
) -> None:
    fake.paid.clear()
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, fail="temporary_once")
    run = await run_once(sessions, clean_db, run)
    assert (run.status, run.retries, run.progress, run.message) == ("completed", 1, 100, "Đang làm")
    assert fake.paid == [str(run.id)]


@pytest.mark.parametrize(
    ("kind", "data", "retries", "code"),
    [
        ("write", {"fail": "temporary"}, 1, "internal_error"),
        ("write", {"fail": "crash"}, 0, "internal_error"),
        ("write", {"fail": "save"}, 0, "internal_error"),
        ("short", {"seconds": 5}, 0, "took_too_long"),
    ],
)
async def test_loi_thi_hoan_du_va_bai_giu_nguyen(
    sessions: Sessions,
    clean_db: Settings,
    caplog: pytest.LogCaptureFixture,
    kind: str,
    data: dict[str, Any],
    retries: int,
    code: str,
) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, kind, slide="bí mật", **data)
    run = await run_once(sessions, clean_db, run)
    assert (run.status, run.retries, run.error_code, run.refunded) == ("failed", retries, code, 10)
    assert await deck(sessions, run) is None
    assert await balance(sessions, lesson) == 1000
    assert str(run.id) in caplog.text
    assert "bí mật" not in caplog.text


async def test_hoan_mot_phan(sessions: Sessions, clean_db: Settings) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, expected=30, images=3, refund=10)
    run = await run_once(sessions, clean_db, run)
    assert (run.status, run.cost, run.refunded) == ("completed", 30, 10)
    assert await entries(sessions, run) == {"charge": -30, "refund": 10}


async def test_dung_viec_dang_chay(sessions: Sessions, clean_db: Settings) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, seconds=20)
    stop = asyncio.Event()
    task = asyncio.create_task(worker(sessions, clean_db).run(stop))
    await until_status(sessions, run, RunStatus.RUNNING)
    run = await cancel(sessions, run)
    assert (run.status, run.refunded) == ("cancelled", 0)
    # Chỗ làm việc được trả ngay ở nhịp sống kế tiếp, không đợi hết 20 giây.
    runs = [
        await open_run(sessions, lesson, seconds=0.1) for lesson in await seed(sessions, users=3)
    ]
    for item in runs:
        await until_status(sessions, item, RunStatus.COMPLETED)
    stop.set()
    await asyncio.wait_for(task, 5)


async def test_tat_worker_thi_tra_viec_ve_hang_doi(sessions: Sessions, clean_db: Settings) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson, seconds=20)
    stop = asyncio.Event()
    task = asyncio.create_task(worker(sessions, clean_db).run(stop))
    await until_status(sessions, run, RunStatus.RUNNING)
    stop.set()
    await asyncio.wait_for(task, 5)
    run = await reload(sessions, run)
    assert (run.status, run.retries, run.refunded) == ("queued", 0, 0)


async def test_viec_dai_khong_chan_nhom_khac(sessions: Sessions, clean_db: Settings) -> None:
    lessons = await seed(sessions, lessons=3)
    films = [
        await open_run(sessions, lesson, "film", expected=15, seconds=20) for lesson in lessons
    ]
    write = await open_run(sessions, lessons[0])
    await run_once(sessions, clean_db, write)
    # Nhóm video chỉ có một chỗ.
    leases = [(await reload(sessions, film)).lease for film in films]
    assert sorted(leases) == [0, 0, 1]


async def test_viec_cua_package_da_tat_thi_duoc_hoan(
    sessions: Sessions, clean_db: Settings
) -> None:
    [lesson] = await seed(sessions)
    run = await open_run(sessions, lesson)
    await Worker(clean_db, sessions, RunKinds(), fake.TIMING).reap()
    run = await reload(sessions, run)
    assert (run.status, run.error_code, run.refunded) == ("failed", "package_unavailable", 10)


async def test_so_lech_thi_bao(
    clean_db: Settings, sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    [lesson] = await seed(sessions)
    async with sessions.begin() as db:
        await db.execute(update(User).values(credit_balance=7))
    await worker(sessions, clean_db).audit()
    assert f"Sổ credit lệch: {lesson.user_id} có 7, sổ ghi 1000" in caplog.text
    async with sessions.begin() as db:
        await db.execute(update(User).values(credit_balance=1000))


# --- Mở lần chạy ---


async def test_viec_nao_chay_cung_viec_nao(sessions: Sessions) -> None:
    [lesson] = await seed(sessions)
    film = await open_run(sessions, lesson, "film", expected=15)
    write = await open_run(sessions, lesson)
    assert await outcome(open_run(sessions, lesson, "film", expected=15)) == "run_active"
    assert await outcome(open_run(sessions, lesson, "supply", expected=0)) == "run_active"
    await cancel(sessions, write)
    await open_run(sessions, lesson, "supply", expected=0)
    await open_run(sessions, lesson, "supply", expected=0)
    assert await outcome(open_run(sessions, lesson)) == "run_active"
    await cancel(sessions, film)
    await open_run(sessions, lesson, "film", expected=15)


async def test_toi_da_20_lan_mo_moi_phut(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=25)
    got = await asyncio.gather(*(outcome(open_run(sessions, lesson)) for lesson in lessons))
    assert got.count("too_many_requests") == 5
    async with sessions.begin() as db:
        await db.execute(text("UPDATE runs SET created_at = created_at - interval '1 minute'"))
    await cancel(sessions, next(run for run in got if isinstance(run, Run)))
    free = next(x for x, run in zip(lessons, got, strict=True) if isinstance(run, str))
    await open_run(sessions, free)


async def test_luot_mien_phi_tinh_theo_ngay(sessions: Sessions) -> None:
    lessons = await seed(sessions, lessons=2)
    await open_run(sessions, lessons[0], "free", expected=0)
    async with sessions.begin() as db:
        await db.execute(update(QuotaUse).values(day=QuotaUse.day - 1))
    await open_run(sessions, lessons[1], "free", expected=0)


async def test_api(
    client: httpx2.AsyncClient, new_user: NewUser, db: AsyncSession, sessions: Sessions
) -> None:
    user = await new_user()
    [other] = await seed(sessions)
    lesson = Lesson(id=uuid4(), user_id=user.id, title="Bài")
    untitled = Lesson(id=uuid4(), user_id=user.id)
    db.add_all([lesson, untitled])
    await db.commit()
    url = f"lessons/{lesson.id}/runs"
    body = {"kind": "write", "input": {}, "expected_cost": 10, "request_id": str(uuid4())}
    assert (await client.post(url, json=body)).status_code == 401
    await client.post("auth/login", json={"email": user.email, "password": PASSWORD})

    async def refused(path: str = url, **change: Any) -> tuple[int, str, Any]:
        response = await client.post(path, json=body | change)
        error = response.json()
        return response.status_code, error["code"], error["details"]

    assert await refused() == (402, "not_enough_credit", {"needed": 10, "balance": 0})
    await change_balance(db, user.id, EntryKind.GRANT, 50)
    await db.commit()
    assert await refused(expected_cost=8) == (409, "cost_changed", {"cost": 10})
    assert (await refused(kind="khong-co"))[:2] == (422, "invalid_input")
    status, code, details = await refused(input={"seconds": "x"})
    assert (status, code) == (422, "invalid_input")
    assert details["fields"][0]["at"] == ["body", "input", "seconds"]
    assert (await refused(input={"slide": "a\x00"}))[:2] == (422, "invalid_input")
    assert (await refused(f"lessons/{untitled.id}/runs"))[:2] == (409, "not_ready")
    assert (await refused(f"lessons/{other.id}/runs"))[0] == 404

    opened = await client.post(url, json=body)
    assert opened.status_code == 202
    run = opened.json()
    assert (run["status"], run["cost"], run["error"]) == ("queued", 10, None)
    assert (await client.post(url, json=body)).json()["id"] == run["id"]
    assert (await client.get(f"runs/{run['id']}")).json() == run
    stopped = (await client.post(f"runs/{run['id']}/cancel")).json()
    assert (stopped["status"], stopped["refunded"]) == ("cancelled", 10)
    assert (await client.post(f"runs/{run['id']}/cancel")).json() == stopped
    assert (await client.get("me")).json()["credit_balance"] == 50

    theirs = await open_run(sessions, other)
    assert (await client.get(f"runs/{theirs.id}")).status_code == 404
    assert (await client.post(f"runs/{theirs.id}/cancel")).status_code == 404
    assert (await reload(sessions, theirs)).status == "queued"


async def test_viec_dinh_ky(app: FastAPI) -> None:
    times = 0
    stop = asyncio.Event()

    async def job() -> None:
        nonlocal times
        times += 1
        if times == 1:
            raise RuntimeError("hỏng một lần")
        stop.set()

    jobs = [Job(timedelta(milliseconds=10), job)]
    async with asyncio.timeout(5):
        await Worker(app.state.settings, app.state.sessions, fake.KINDS, jobs=jobs).run(stop)
    assert times >= 2  # lỗi một lần thì lần sau vẫn chạy
