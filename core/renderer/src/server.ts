/**
 * Dịch vụ đo và chụp slide, chỉ mở trong mạng nội bộ (spec/core/07, mục 6).
 *
 *     POST /measure  {slides, files, urgent?}       → {slides: [{id, problems, elements}]}
 *     POST /shot     {slide, files, step, urgent?}  → PNG
 *
 * `slides` đúng mẫu `SlideView` của API, `files` là đường dẫn theo mã file. `urgent`: có giáo viên
 * đang chờ.
 */
import { createHash, timingSafeEqual } from "node:crypto";
import { createServer, type IncomingMessage, type Server } from "node:http";
import { RenderError } from "./errors.ts";
import type { Files, Painter, Slide } from "./painter.ts";
import { Queue } from "./queue.ts";

const MAX_BODY = 20 * 1024 * 1024;

type Options = { key: string; slots: number; painter: Pick<Painter, "measure" | "shoot"> };
type Input = Record<string, unknown>;

export function createRenderer({ key, slots, painter }: Options): Server {
  const queue = new Queue(slots);

  async function measure(input: Input, signal: AbortSignal): Promise<string> {
    const { slides } = input;
    if (!Array.isArray(slides) || !slides.every(isSlide)) throw badInput();
    const files = readFiles(input);
    // Từng slide xếp hàng riêng, nên bộ slide dài không chặn việc gấp đến sau.
    const measured = slides.map((slide) =>
      queue.run(input.urgent === true, signal, () => painter.measure(slide, files)),
    );
    return JSON.stringify({ slides: await Promise.all(measured) });
  }

  async function shoot(input: Input, signal: AbortSignal): Promise<Buffer> {
    const { slide, step } = input;
    if (!isSlide(slide) || typeof step !== "number") throw badInput();
    if (!Number.isInteger(step) || step < 0 || step > slide.steps.length) throw badInput();
    const files = readFiles(input);
    return queue.run(input.urgent === true, signal, () => painter.shoot(slide, files, step));
  }

  return createServer(async (request, response) => {
    const send = (status: number, type: string, body: string | Buffer) =>
      response.writeHead(status, { "content-type": type }).end(body);
    const route = `${request.method} ${request.url}`;
    if (route === "GET /health") return send(200, "application/json", '{"status":"ok"}');

    const gone = new AbortController();
    // Một slide lỗi, hoặc nơi gọi ngắt kết nối, thì các slide còn xếp hàng cũng bỏ.
    response.on("close", () => gone.abort());
    try {
      if (!sameKey(request.headers.authorization, `Bearer ${key}`)) {
        throw new RenderError(401, "wrong_key");
      }
      if (route === "POST /measure") {
        send(200, "application/json", await measure(await readJson(request), gone.signal));
      } else if (route === "POST /shot") {
        send(200, "image/png", await shoot(await readJson(request), gone.signal));
      } else {
        throw new RenderError(404, "not_found");
      }
    } catch (error) {
      if (gone.signal.aborted) return;
      const known = error instanceof RenderError ? error : new RenderError(500, "internal");
      if (known !== error) console.error(error);
      send(known.status, "application/json", JSON.stringify({ code: known.code }));
    }
  });
}

function badInput(): RenderError {
  return new RenderError(422, "invalid_input");
}

function isObject(value: unknown): value is Input {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isSlide(value: unknown): value is Slide {
  return isObject(value) && typeof value.id === "string" && Array.isArray(value.steps);
}

function readFiles({ files }: Input): Files {
  if (!isObject(files) || !Object.values(files).every((url) => typeof url === "string")) {
    throw badInput();
  }
  return files as Files;
}

/** So khóa sao cho thời gian so không để lộ đã đúng tới đâu. */
function sameKey(given: string | undefined, expected: string): boolean {
  const digest = (text: string) => createHash("sha256").update(text).digest();
  return timingSafeEqual(digest(given ?? ""), digest(expected));
}

async function readJson(request: IncomingMessage): Promise<Input> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of request as AsyncIterable<Buffer>) {
    size += chunk.length;
    if (size > MAX_BODY) throw new RenderError(413, "too_large");
    chunks.push(chunk);
  }
  try {
    const value: unknown = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    if (isObject(value)) return value;
  } catch {
    // Báo chung ở dưới.
  }
  throw badInput();
}
