import assert from "node:assert/strict";
import { once } from "node:events";
import type { AddressInfo } from "node:net";
import { type TestContext, test } from "node:test";
import { RenderError } from "./errors.ts";
import { createRenderer } from "./server.ts";

const SLIDE = { id: "s1", steps: [{ id: "b1.a" }] };

/** Chạy dịch vụ với phần vẽ giả, trả hàm gọi nó. */
async function serve(t: TestContext) {
  const painter = {
    measure: async ({ id }: { id: string }) => {
      if (id === "hỏng") throw new RenderError(500, "render_failed");
      return { id, elements: [] };
    },
    shoot: async (_slide: unknown, _files: unknown, step: number) => Buffer.from(`ảnh ${step}`),
  };
  const server = createRenderer({ key: "khoa", slots: 1, painter }).listen(0, "127.0.0.1");
  t.after(() => server.close());
  await once(server, "listening");
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  return (path: string, body?: unknown, key = "khoa") =>
    fetch(base + path, {
      method: body === undefined ? "GET" : "POST",
      headers: { authorization: `Bearer ${key}` },
      body: typeof body === "string" ? body : JSON.stringify(body),
    });
}

test("không có khóa đúng thì chỉ xem được /health", async (t) => {
  const call = await serve(t);
  assert.equal((await call("/health", undefined, "sai")).status, 200);
  for (const path of ["/measure", "/shot", "/khac"]) {
    assert.equal((await call(path, { slides: [], files: {} }, "sai")).status, 401);
  }
  assert.equal((await call("/khac", {})).status, 404);
});

test("đo và chụp", async (t) => {
  const call = await serve(t);
  const measured = await call("/measure", { slides: [SLIDE, { ...SLIDE, id: "s2" }], files: {} });
  const { slides } = (await measured.json()) as { slides: { id: string }[] };
  assert.deepEqual(slides.map(({ id }) => id), ["s1", "s2"]);
  const shot = await call("/shot", { slide: SLIDE, files: {}, step: 1 });
  assert.equal(shot.headers.get("content-type"), "image/png");
  assert.equal(await shot.text(), "ảnh 1");
});

test("một slide lỗi thì báo lỗi, và lần gọi sau vẫn chạy", async (t) => {
  const call = await serve(t);
  const slides = [SLIDE, { ...SLIDE, id: "hỏng" }, SLIDE];
  const failed = await call("/measure", { slides, files: {} });
  assert.equal(failed.status, 500);
  assert.deepEqual(await failed.json(), { code: "render_failed" });
  assert.equal((await call("/measure", { slides: [SLIDE], files: {} })).status, 200);
});

test("dữ liệu sai thì từ chối", async (t) => {
  const call = await serve(t);
  const wrong: [string, unknown][] = [
    ["/measure", "không phải JSON"],
    ["/measure", []],
    ["/measure", { slides: [{}], files: {} }],
    ["/measure", { slides: [SLIDE], files: { a: 1 } }],
    ["/shot", { slide: SLIDE, files: {} }],
    ["/shot", { slide: SLIDE, files: {}, step: 2 }],
    ["/shot", { slide: SLIDE, files: {}, step: 0.5 }],
  ];
  for (const [path, body] of wrong) assert.equal((await call(path, body)).status, 422);
});
