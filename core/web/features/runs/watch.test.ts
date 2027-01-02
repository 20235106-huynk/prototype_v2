import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";
import type { LessonRuns, RunView } from "../../lib/api.gen.ts";
import { resultText, stopQuestion } from "./messages.ts";
import { type Channel, POLL_MS, watchRuns } from "./watch.ts";

function run(id: string, changes: Partial<RunView> = {}): RunView {
  return {
    id,
    lesson_id: "bai",
    kind: "slides",
    status: "running",
    progress: 10,
    message: "",
    cost: 10,
    refunded: 0,
    error: null,
    created_at: `2027-01-01T00:00:0${id}Z`,
    finished_at: null,
    ...changes,
  };
}

class FakeChannel implements Channel {
  closed = false;
  listeners: Record<string, (event: { data: string }) => void> = {};
  addEventListener(name: string, listener: (event: { data: string }) => void) {
    this.listeners[name] = listener;
  }
  close() {
    this.closed = true;
  }
  async send(name: string, data: unknown) {
    this.listeners[name]?.({ data: JSON.stringify(data) });
    await settle();
  }
}

async function settle() {
  for (let i = 0; i < 10; i++) await Promise.resolve();
}

async function tick() {
  mock.timers.tick(POLL_MS);
  await settle();
}

function start(server: { activity: LessonRuns | Error; runs?: Record<string, RunView> }) {
  const channels: FakeChannel[] = [];
  const seen = { runs: [] as RunView[], versions: [] as number[], errors: [] as unknown[], polls: 0 };
  const watch = watchRuns(
    {
      openChannel() {
        const channel = new FakeChannel();
        channels.push(channel);
        return channel;
      },
      async readActivity() {
        seen.polls += 1;
        if (server.activity instanceof Error) throw server.activity;
        return server.activity;
      },
      async readRun(id) {
        const found = server.runs?.[id];
        assert.ok(found, `không được hỏi ${id}`);
        return found;
      },
    },
    {
      onRuns: (runs) => (seen.runs = runs),
      onVersion: (version) => seen.versions.push(version),
      onError: (reason) => seen.errors.push(reason),
    },
  );
  const last = () => channels.at(-1) as FakeChannel;
  return { channels, seen, watch, last };
}

beforeEach(() => {
  mock.timers.reset();
  mock.timers.enable({ apis: ["setInterval"] });
});

test("kênh chạy tốt thì không hỏi lại", async () => {
  const { seen, last, watch } = start({ activity: new Error("không được gọi") });
  await last().send("snapshot", { runs: [run("1")], content_version: 3 });
  await last().send("run", run("1", { progress: 60 }));
  await last().send("run", run("2"));
  await last().send("lesson", { content_version: 4 });
  await tick();
  assert.deepEqual(seen.runs.map((item) => [item.id, item.progress]), [["1", 60], ["2", 10]]);
  assert.deepEqual(seen.versions, [3, 4]);
  assert.equal(seen.polls, 0);
  watch.stop();
  assert.ok(last().closed);
});

test("mất kênh thì hỏi mỗi 3 giây, có kênh lại thì thôi", async () => {
  const server = { activity: { runs: [run("1", { progress: 50 })], content_version: 3 } };
  const { channels, seen, last } = start(server);
  await last().send("snapshot", { runs: [run("1")], content_version: 3 });
  await last().send("error", null);
  assert.ok(channels[0]?.closed);
  await tick();
  await tick();
  assert.equal(seen.polls, 2);
  assert.equal(seen.runs[0]?.progress, 50);
  assert.equal(channels.length, 2);
  await last().send("snapshot", { runs: [run("1", { progress: 70 })], content_version: 3 });
  await tick();
  assert.equal(seen.polls, 2);
  assert.equal(seen.runs[0]?.progress, 70);
  assert.deepEqual(seen.versions, [3]);
});

test("kênh mở mà không có tin gì thì vẫn hỏi", async () => {
  const { channels, seen } = start({ activity: { runs: [run("1")], content_version: 0 } });
  await tick();
  assert.equal(seen.runs.length, 1);
  assert.equal(channels.length, 1);
});

test("việc kết thúc trong lúc mất kênh vẫn hiện kết quả", async () => {
  const done = run("1", { status: "completed", progress: 100 });
  const { seen, last } = start({ activity: { runs: [], content_version: 1 }, runs: { 1: done } });
  await last().send("snapshot", { runs: [run("1")], content_version: 0 });
  await last().send("error", null);
  await tick();
  assert.equal(seen.runs[0]?.status, "completed");
  assert.deepEqual(seen.versions, [0, 1]);
  await tick();
  assert.equal(seen.runs.length, 1);
});

test("tin về muộn không làm sống lại việc đã dừng", async () => {
  const { seen, last, watch } = start({ activity: new Error() });
  await last().send("snapshot", { runs: [run("1")], content_version: 0 });
  watch.add(run("1", { status: "cancelled" }));
  await last().send("run", run("1", { progress: 20 }));
  assert.equal(seen.runs[0]?.status, "cancelled");
});

test("máy chủ không trả lời thì báo, trả lời lại thì bỏ báo", async () => {
  const server: { activity: LessonRuns | Error } = { activity: new Error("mất mạng") };
  const { seen, last } = start(server);
  await last().send("error", null);
  await tick();
  assert.ok(seen.errors[0] instanceof Error);
  server.activity = { runs: [], content_version: 0 };
  await tick();
  assert.equal(seen.errors.at(-1), null);
});

test("câu báo nói đúng số credit được hoàn", () => {
  assert.match(resultText(run("1", { status: "cancelled", refunded: 10 })), /hoàn 10 credit/);
  assert.match(resultText(run("1", { status: "cancelled" })), /không được hoàn/);
  assert.doesNotMatch(resultText(run("1", { status: "cancelled", cost: 0 })), /credit/);
  assert.match(resultText(run("1", { status: "failed", refunded: 10 })), /chưa xong.*hoàn 10/);
  assert.match(stopQuestion(run("1", { status: "queued" })), /được hoàn 10/);
  assert.match(stopQuestion(run("1")), /không được hoàn 10/);
});
