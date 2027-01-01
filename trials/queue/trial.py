"""Thử hàng đợi, khóa và credit của core/05 trên PostgreSQL thật. Giờ hạn được rút ngắn để chạy nhanh."""
import asyncio, json, multiprocessing as mp, os, random, signal, time, uuid
import asyncpg

DSN = os.environ["DSN"]
STALE, RETRY_AFTER, BEAT = 1.5, 0.3, 0.3
SCHEMA = """
DROP SCHEMA IF EXISTS t CASCADE; CREATE SCHEMA t; SET search_path=t;
CREATE TABLE users(id int PRIMARY KEY, balance int NOT NULL CHECK(balance>=0), start int NOT NULL);
CREATE TABLE lessons(id int PRIMARY KEY, user_id int NOT NULL REFERENCES users, deck jsonb NOT NULL DEFAULT '{}', version int NOT NULL DEFAULT 0);
CREATE TABLE runs(id uuid PRIMARY KEY, lesson_id int NOT NULL REFERENCES lessons ON DELETE CASCADE, user_id int NOT NULL REFERENCES users,
  kind text NOT NULL, slide text, status text NOT NULL DEFAULT 'queued', work float NOT NULL DEFAULT 0, lease int NOT NULL DEFAULT 0, retries int NOT NULL DEFAULT 0,
  run_after timestamptz NOT NULL DEFAULT now(), beat timestamptz, cost int NOT NULL, request_id text NOT NULL, created timestamptz NOT NULL DEFAULT clock_timestamp(), UNIQUE(user_id,request_id));
CREATE UNIQUE INDEX one_writer ON runs(lesson_id) WHERE status IN('queued','running');
CREATE INDEX pick ON runs(run_after) WHERE status='queued';
CREATE TABLE credit_entries(id bigserial PRIMARY KEY, user_id int NOT NULL, run_id uuid NOT NULL, type text NOT NULL, amount int NOT NULL, after int NOT NULL, UNIQUE(run_id,type));
CREATE TABLE quota_uses(user_id int, run_id uuid PRIMARY KEY);
CREATE TABLE executions(run_id uuid, lease int, pid int);
"""
FREE = 1


class Refused(Exception): ...


async def connect(): return await asyncpg.connect(DSN, server_settings={"search_path": "t"})
async def pool(n): return await asyncpg.create_pool(DSN, min_size=n, max_size=n, server_settings={"search_path": "t"})


async def money(c, user, run, type_, amount):
    after = await c.fetchval("UPDATE users SET balance=balance+$2 WHERE id=$1 RETURNING balance", user, amount)
    await c.execute("INSERT INTO credit_entries(user_id,run_id,type,amount,after) VALUES($1,$2,$3,$4,$5)", user, run, type_, amount, after)


async def refund(c, run):
    """Gọi khi đang khóa bài và lần chạy."""
    await c.fetchval("SELECT 1 FROM users WHERE id=$1 FOR NO KEY UPDATE", run["user_id"])
    if run["cost"]: await money(c, run["user_id"], run["id"], "refund", run["cost"])
    await c.execute("DELETE FROM quota_uses WHERE run_id=$1", run["id"])


async def open_run(c, lesson, request, *, kind="slides", price=10, expected=None, slide=None, work=0.0):
    async with c.transaction():
        user = await c.fetchval("SELECT user_id FROM lessons WHERE id=$1 FOR NO KEY UPDATE", lesson)
        old = await c.fetchrow("SELECT id,lesson_id,kind FROM runs WHERE user_id=$1 AND request_id=$2", user, request)
        if old:
            if (old["lesson_id"], old["kind"]) != (lesson, kind): raise Refused("request_reused")
            return old["id"]
        if await c.fetchval("SELECT 1 FROM runs WHERE lesson_id=$1 AND status IN('queued','running')", lesson): raise Refused("run_active")
        balance = await c.fetchval("SELECT balance FROM users WHERE id=$1 FOR NO KEY UPDATE", user)
        cost = price
        if kind == "outline": cost = 0 if await c.fetchval("SELECT count(*) FROM quota_uses WHERE user_id=$1", user) < FREE else 1
        if expected is not None and cost != expected: raise Refused("cost_changed")
        if balance < cost: raise Refused("not_enough_credit")
        rid = uuid.uuid4()
        await c.execute("INSERT INTO runs(id,lesson_id,user_id,kind,slide,work,cost,request_id) VALUES($1,$2,$3,$4,$5,$6,$7,$8)", rid, lesson, user, kind, slide, work, cost, request)
        if kind == "outline" and not cost: await c.execute("INSERT INTO quota_uses VALUES($1,$2)", user, rid)
        if cost: await money(c, user, rid, "charge", -cost)
        await c.execute("SELECT pg_notify('events',$1)", str(rid))
        return rid


async def claim(c):
    return await c.fetchrow("""UPDATE runs SET status='running',lease=lease+1,beat=clock_timestamp() WHERE id=(
      SELECT id FROM runs WHERE status='queued' AND run_after<=clock_timestamp() ORDER BY run_after LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING *""")


async def lock(c, rid):
    lesson = await c.fetchval("SELECT lesson_id FROM runs WHERE id=$1", rid)
    await c.fetchval("SELECT 1 FROM lessons WHERE id=$1 FOR NO KEY UPDATE", lesson)
    return await c.fetchrow("SELECT * FROM runs WHERE id=$1 FOR NO KEY UPDATE", rid)


async def finish(c, rid, lease):
    async with c.transaction():
        run = await lock(c, rid)
        if run["status"] != "running" or run["lease"] != lease: return False
        deck = json.loads(await c.fetchval("SELECT deck FROM lessons WHERE id=$1", run["lesson_id"]))
        deck[run["slide"] or "all"] = deck.get(run["slide"] or "all", 0) + 1
        await c.execute("UPDATE lessons SET deck=$2,version=version+1 WHERE id=$1", run["lesson_id"], json.dumps(deck))
        await c.execute("UPDATE runs SET status='completed' WHERE id=$1", rid); return True


async def cancel(c, rid):
    async with c.transaction():
        run = await lock(c, rid)
        if run["status"] not in ("queued", "running"): return run["status"]
        await c.execute("UPDATE runs SET status='cancelled' WHERE id=$1", rid)
        if run["status"] == "queued": await refund(c, run)
        return "cancelled_" + run["status"]


async def give_back(c, rid, lease):  # Tắt worker để nâng cấp: không tính là lượt thử
    return await c.execute("UPDATE runs SET status='queued' WHERE id=$1 AND lease=$2 AND status='running'", rid, lease)


async def reap(c):
    for row in await c.fetch("SELECT id FROM runs WHERE status='running' AND beat<clock_timestamp()-make_interval(secs=>$1)", STALE):
        async with c.transaction():
            run = await lock(c, row["id"])
            if run["status"] != "running" or not await c.fetchval("SELECT beat<clock_timestamp()-make_interval(secs=>$2) FROM runs WHERE id=$1", run["id"], STALE): continue
            if run["retries"] < 1: await c.execute("UPDATE runs SET status='queued',retries=retries+1,run_after=clock_timestamp()+make_interval(secs=>$2) WHERE id=$1", run["id"], RETRY_AFTER)
            else:
                await c.execute("UPDATE runs SET status='failed' WHERE id=$1", run["id"]); await refund(c, run)


async def worker_loop():
    c, c2 = await connect(), await connect()
    while True:
        run = await claim(c)
        if not run: await asyncio.sleep(.05); continue
        await c.execute("INSERT INTO executions VALUES($1,$2,$3)", run["id"], run["lease"], os.getpid())
        async def beat():
            while True:
                await asyncio.sleep(BEAT); await c2.execute("UPDATE runs SET beat=clock_timestamp() WHERE id=$1 AND lease=$2 AND status='running'", run["id"], run["lease"])
        b = asyncio.create_task(beat()); await asyncio.sleep(run["work"]); b.cancel(); await asyncio.gather(b, return_exceptions=True)
        if c2.is_closed(): c2 = await connect()  # hủy giữa câu lệnh có thể đóng kết nối
        await finish(c, run["id"], run["lease"])


def worker(): asyncio.run(worker_loop())
def start(n=1):
    ps = [mp.Process(target=worker, daemon=True) for _ in range(n)]; [p.start() for p in ps]; return ps
def stop(ps):
    for p in ps: p.kill(); p.join()
async def until(fn, secs=20):
    end = time.time() + secs
    while time.time() < end:
        if await fn(): return
        await asyncio.sleep(.05)
    raise AssertionError("hết giờ chờ")


async def reset(c, lessons=1, balance=100000, users=1):
    await c.execute(SCHEMA)
    await c.executemany("INSERT INTO users VALUES($1,$2,$2)", [(u, balance) for u in range(users)])
    await c.executemany("INSERT INTO lessons(id,user_id) VALUES($1,$2)", [(i, i % users) for i in range(lessons)])
async def books(c):
    assert await c.fetchval("SELECT count(*) FROM users u WHERE balance<>start+COALESCE((SELECT sum(amount) FROM credit_entries WHERE user_id=u.id),0)") == 0, "sổ lệch"
async def one(c, rid): return await c.fetchrow("SELECT r.*,(SELECT count(*) FROM credit_entries WHERE run_id=r.id AND type='refund') AS refunds,(SELECT deck FROM lessons WHERE id=r.lesson_id) AS deck FROM runs r WHERE id=$1", rid)


async def t_no_double(c):
    await reset(c, 600)
    for i in range(600): await open_run(c, i, f"r{i}")
    t = time.time(); ps = start(4)
    async def done(): return await c.fetchval("SELECT count(*) FROM runs WHERE status='completed'") == 600
    await until(done, 40); stop(ps); secs = time.time() - t
    assert await c.fetchval("SELECT count(*) FROM executions") == 600
    assert await c.fetchval("SELECT count(DISTINCT pid) FROM executions") == 4
    return f"600 việc, 4 worker, mỗi việc chạy đúng một lần, {secs:.1f}s"

async def t_crash(c):
    await reset(c); rid = await open_run(c, 0, "a", work=1.5); ps = start(1)
    async def running(): return (await one(c, rid))["status"] == "running"
    await until(running); stop(ps); ps = start(1)
    async def done(): await reap(c); return (await one(c, rid))["status"] == "completed"
    await until(done); stop(ps); r = await one(c, rid)
    assert (r["retries"], r["lease"], r["refunds"], r["deck"]) == (1, 2, 0, '{"all": 1}'), r
    return "giết worker: việc được thử lại và xong, trừ credit một lần"

async def t_crash_twice(c):
    await reset(c); rid = await open_run(c, 0, "a", work=5); p = await pool(5)
    for _ in range(2):
        ps = start(1)
        async def running(): return (await one(c, rid))["status"] == "running"
        await until(running); stop(ps)
        async def gone():
            async def r():
                async with p.acquire() as k: await reap(k)
            await asyncio.gather(*[r() for _ in range(5)]); return (await one(c, rid))["status"] != "running"
        await until(gone)
    await p.close(); r = await one(c, rid); assert (r["status"], r["refunds"], r["deck"]) == ("failed", 1, "{}"), r
    return "chết hai lần, 5 bộ thu hồi cùng lúc: hoàn đúng một lần, bài không đổi"

async def t_zombie(c):
    await reset(c); rid = await open_run(c, 0, "a", work=1); a = start(1)
    async def running(): return (await one(c, rid))["status"] == "running"
    await until(running); os.kill(a[0].pid, signal.SIGSTOP); b = start(1)
    async def done(): await reap(c); return (await one(c, rid))["status"] == "completed"
    await until(done); os.kill(a[0].pid, signal.SIGCONT); await asyncio.sleep(2); alive = a[0].is_alive(); stop(a + b)
    r = await one(c, rid); assert alive and r["deck"] == '{"all": 1}' and await c.fetchval("SELECT count(*) FROM executions") == 2, r
    return "worker bị treo rồi tỉnh lại: không ghi đè được"

async def t_upgrade(c):
    await reset(c); rid = await open_run(c, 0, "a"); old = await claim(c); await give_back(c, rid, old["lease"]); new = await claim(c)
    assert new["retries"] == 0 and not await finish(c, rid, old["lease"]) and await finish(c, rid, new["lease"])
    return "nâng cấp: không mất lượt thử, worker cũ không ghi được"

async def parallel(n, fn):
    p = await pool(n)
    async def go(i):
        async with p.acquire() as k:
            try: return await fn(k, i)
            except Refused as e: return str(e)
    out = await asyncio.gather(*[go(i) for i in range(n)]); await p.close(); return out

async def t_open_race(c):
    await reset(c, 20); out = await parallel(20, lambda k, i: open_run(k, 0, f"r{i}")); assert out.count("run_active") == 19
    out = await parallel(20, lambda k, i: open_run(k, 1, "same")); assert len(set(out)) == 1
    assert await c.fetchval("SELECT balance FROM users") == 100000 - 20
    try: await open_run(c, 2, "same"); raise AssertionError
    except Refused as e: assert str(e) == "request_reused"
    return "20 yêu cầu cùng lúc: một lần chạy, trừ một lần; gửi lại thì nhận lần cũ"

async def t_quota(c):
    await reset(c, 20); out = await parallel(20, lambda k, i: open_run(k, i, f"q{i}", kind="outline", expected=0))
    assert out.count("cost_changed") == 19 and await c.fetchval("SELECT balance FROM users") == 100000
    return "lượt miễn phí cuối, 20 bài cùng lúc: một bài được dùng, không ai bị trừ ngầm"

async def t_balance(c):
    await reset(c, 20, balance=25); out = await parallel(20, lambda k, i: open_run(k, i, f"b{i}"))
    assert out.count("not_enough_credit") == 18 and await c.fetchval("SELECT balance FROM users") == 5
    return "số dư đủ cho 2 việc, 20 yêu cầu: đúng 2 việc chạy"

async def t_cancel_race(c):
    await reset(c, 400); seen = {}; p = await pool(8)
    async def go(i):
        async with p.acquire() as a, p.acquire() as b:
            rid = await open_run(a, i, f"c{i}")
            async def work():
                await asyncio.sleep(random.random() * .002); run = await a.fetchrow("UPDATE runs SET status='running',lease=lease+1,beat=now() WHERE id=$1 AND status='queued' RETURNING lease", rid)
                return bool(run) and await finish(a, rid, run["lease"])
            async def halt(): await asyncio.sleep(random.random() * .006); return await cancel(b, rid)
            wrote, how = await asyncio.gather(work(), halt()); r = await one(a, rid)
            assert wrote == (r["status"] == "completed") == (r["deck"] != "{}") and r["refunds"] == (how == "cancelled_queued"), (wrote, how, r)
            seen[how] = seen.get(how, 0) + 1
    for k in range(0, 400, 4): await asyncio.gather(*[go(i) for i in range(k, k + 4)])
    await p.close(); assert len(seen) == 3, seen; return f"dừng đúng lúc kết thúc, 400 lần: {seen}, không lần nào vừa ghi vừa hoàn"

async def t_save_race(c):
    await reset(c); p = await pool(2)
    for i in range(200):
        rid = await open_run(c, 0, f"s{i}", slide="s2"); lease = (await claim(c))["lease"]
        async def save():
            async with p.acquire() as k, k.transaction():
                deck = json.loads(await k.fetchval("SELECT deck FROM lessons WHERE id=0 FOR NO KEY UPDATE")); await asyncio.sleep(0)
                deck["s1"] = deck.get("s1", 0) + 1; await k.execute("UPDATE lessons SET deck=$1,version=version+1 WHERE id=0", json.dumps(deck))
        async def end():
            async with p.acquire() as k: await finish(k, rid, lease)
        await asyncio.gather(save(), end())
    await p.close(); deck = json.loads(await c.fetchval("SELECT deck FROM lessons")); assert deck == {"s1": 200, "s2": 200}, deck
    return "lưu slide 1 cùng lúc AI ghi slide 2, 200 lần: không mất lần nào"

async def t_deadlock(c):
    await reset(c, 12, users=3); p = await pool(16); end = time.time() + 12; n, dead = 0, 0
    async def go(k):
        nonlocal n, dead
        while time.time() < end:
            async with p.acquire() as a:
                try:
                    match random.randrange(5):
                        case 0 | 1: await open_run(a, random.randrange(12), uuid.uuid4().hex)
                        case 2:
                            if r := await claim(a): await finish(a, r["id"], r["lease"])
                        case 3:
                            if r := await a.fetchval("SELECT id FROM runs WHERE status IN('queued','running') ORDER BY random() LIMIT 1"): await cancel(a, r)
                        case 4: await a.execute("UPDATE runs SET beat=now()-interval '1 hour' WHERE id=(SELECT id FROM runs WHERE status='running' LIMIT 1 FOR UPDATE SKIP LOCKED)"); await reap(a)
                except Refused: pass
                except asyncpg.DeadlockDetectedError: dead += 1
                n += 1
    await asyncio.gather(*[go(k) for k in range(16)]); await p.close(); assert dead == 0, f"{dead} lần khóa chéo"
    return f"{n} thao tác trộn lẫn trên 16 kết nối: không khóa chéo"

async def t_notify(c):
    await reset(c, 300); got = [asyncio.Queue() for _ in range(50)]; L = await connect()
    await L.add_listener("events", lambda *a: [q.put_nowait(a[3]) for q in got]); t = time.time()
    ids = {str(await open_run(c, i, f"n{i}")) for i in range(300)}
    async def done(): return all(q.qsize() >= 300 for q in got)
    await until(done, 5); assert all({q.get_nowait() for _ in range(300)} == ids for q in got); await L.close()
    return f"một kết nối nghe chia cho 50 trình duyệt: đủ 300 thông báo, {time.time()-t:.1f}s"


async def main():
    c = await connect(); bad = 0
    for t in (t_no_double, t_crash, t_crash_twice, t_zombie, t_upgrade, t_open_race, t_quota, t_balance, t_cancel_race, t_save_race, t_deadlock, t_notify):
        try: note = await t(c); await books(c); print("OK ", note, flush=True)
        except Exception as e: bad += 1; print("HỎNG", t.__name__, repr(e)[:600], flush=True)
    raise SystemExit(bad)

if __name__ == "__main__": asyncio.run(main())
