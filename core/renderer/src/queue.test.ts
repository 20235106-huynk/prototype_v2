import assert from "node:assert/strict";
import { test } from "node:test";
import { Queue } from "./queue.ts";

const stay = new AbortController().signal;
const rest = () => new Promise((done) => setTimeout(done, 1));

test("không làm quá số chỗ, việc gấp đi trước", async () => {
  const queue = new Queue(2);
  const order: string[] = [];
  let running = 0;
  let most = 0;
  const work = (name: string) => async () => {
    order.push(name);
    most = Math.max(most, ++running);
    await rest();
    running -= 1;
  };
  const jobs = ["a", "b", "c", "d"].map((name) => queue.run(false, stay, work(name)));
  jobs.push(queue.run(true, stay, work("gấp")));
  await Promise.all(jobs);
  assert.deepEqual(order, ["a", "b", "gấp", "c", "d"]);
  assert.equal(most, 2);
});

test("việc lỗi vẫn trả chỗ, việc bị bỏ thì không làm", async () => {
  const queue = new Queue(1);
  const gone = new AbortController();
  const failed = queue.run(false, stay, async () => {
    await rest();
    throw new Error("hỏng");
  });
  const dropped = queue.run(false, gone.signal, async () => assert.fail("không được làm"));
  const last = queue.run(false, stay, async () => "xong");
  gone.abort();
  await assert.rejects(failed, /hỏng/);
  await assert.rejects(dropped, { name: "AbortError" });
  assert.equal(await last, "xong");
});
