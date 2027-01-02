/**
 * Vẽ các slide mẫu qua dịch vụ thật, rồi so với ảnh đã duyệt trong `samples/`.
 *
 * Cần web đang chạy với package giả. Đổi cách vẽ có chủ ý thì chạy lại kèm `--update`, xem ảnh mới
 * rồi mới commit. Lệch thì ảnh vừa vẽ và chỗ khác nhau nằm ở `.samples-failed/`.
 */
import assert from "node:assert/strict";
import { once } from "node:events";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import type { AddressInfo } from "node:net";
import pixelmatch from "pixelmatch";
import { PNG } from "pngjs";
import { FILES, SAMPLES } from "../../testing/slides.ts";
import { Painter } from "./painter.ts";
import { createRenderer } from "./server.ts";

const APPROVED = new URL("../samples/", import.meta.url);
const FAILED = new URL("../.samples-failed/", import.meta.url);
// Hai máy có thể làm tròn khác nhau ở vài mép chữ; khung hình có hơn 2 triệu điểm.
const MAX_DIFFERENT = 50;
const KEY = "samples";

const update = process.argv.includes("--update");
const painter = new Painter(process.env.RENDERER_WEB_URL ?? "http://localhost:3010");
const server = createRenderer({ key: KEY, slots: 2, painter }).listen(0, "127.0.0.1");
await once(server, "listening");
const { port } = server.address() as AddressInfo;

async function call(path: string, body: unknown): Promise<Response> {
  const response = await fetch(`http://127.0.0.1:${port}${path}`, {
    method: "POST",
    headers: { authorization: `Bearer ${KEY}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`);
  return response;
}

async function shoot(slide: unknown, step: number): Promise<Buffer> {
  const response = await call("/shot", { slide, files: FILES, step });
  return Buffer.from(await response.arrayBuffer());
}

type Measured = {
  problems: { type: string; zone: string }[];
  elements: { kind: string; step: number; image?: string }[];
};

async function checkMeasures(): Promise<void> {
  const body = { slides: SAMPLES.map(({ slide }) => slide), files: FILES };
  const { slides } = (await (await call("/measure", body)).json()) as { slides: Measured[] };
  for (const [index, { slide, problems }] of SAMPLES.entries()) {
    const found = slides[index];
    assert(found);
    const names = found.problems.map(({ type, zone }) => `${type} ${zone}`);
    assert.deepEqual(names, problems, slide.id);
    for (const { kind, image } of found.elements) {
      assert.equal(image !== undefined, kind === "raster" || kind === "sound", slide.id);
    }
    // Mỗi bước của slide đều làm hiện ra ít nhất một thành phần.
    const steps = new Set(found.elements.map(({ step }) => step));
    for (const step of slide.steps.keys()) assert(steps.has(step + 1), `${slide.id} ${step + 1}`);
  }
}

/** Số điểm ảnh khác với ảnh đã duyệt. */
async function compare(name: string, shot: Buffer): Promise<number> {
  const approved = PNG.sync.read(await readFile(new URL(name, APPROVED)));
  const now = PNG.sync.read(shot);
  const { width, height } = approved;
  const marks = new PNG({ width, height });
  const different = pixelmatch(approved.data, now.data, marks.data, width, height);
  if (different > MAX_DIFFERENT) {
    await mkdir(FAILED, { recursive: true });
    await writeFile(new URL(name, FAILED), shot);
    await writeFile(new URL(name.replace(".png", ".khac.png"), FAILED), PNG.sync.write(marks));
  }
  return different;
}

const wrong: string[] = [];
try {
  await rm(FAILED, { recursive: true, force: true });
  await checkMeasures();
  for (const { slide, problems } of SAMPLES) {
    // Ký hiệu lạ được vẽ bằng phông của máy, nên mỗi máy một khác.
    if (problems.some((problem) => problem.startsWith("missing_glyph"))) continue;
    // Lúc vừa mở và lúc hiện hết, cho gọn.
    for (const step of new Set([0, slide.steps.length])) {
      const name = `${slide.id}-${step}.png`;
      const shot = await shoot(slide, step);
      assert((await shoot(slide, step)).equals(shot), `${name}: hai lần chụp khác nhau`);
      if (update) {
        await writeFile(new URL(name, APPROVED), shot);
        continue;
      }
      const different = await compare(name, shot);
      console.log(`${name}: khác ${different} điểm`);
      if (different > MAX_DIFFERENT) wrong.push(name);
    }
  }
} finally {
  server.close();
  await painter.close();
}
if (wrong.length) throw new Error(`Ảnh khác bản đã duyệt: ${wrong.join(", ")}`);
console.log(update ? "Đã ghi ảnh mới, xem lại trước khi commit" : "Khớp với ảnh đã duyệt");
