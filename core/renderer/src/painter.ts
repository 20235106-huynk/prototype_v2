/** Mở trang `/render` của web bằng Chromium, rồi bảo nó vẽ từng slide để đo và chụp. */
import { type Browser, chromium, type Page } from "playwright-core";
import { RenderError } from "./errors.ts";

/** Renderer chỉ chuyển slide cho trang web, không đọc bên trong. */
export type Slide = { id: string; steps: unknown[] };
export type Files = Record<string, string>;
export type Measured = { id: string; elements: Record<string, unknown>[] };

/** Hàm mà trang `/render` đặt lên `window`. */
type SlideRenderer = {
  draw: (slide: Slide, files: Files, step: number) => Promise<void>;
  measure: () => Measured;
};
declare const window: { slideRenderer?: SlideRenderer };

// Nút của Next, chỉ có trên máy lập trình, không được lọt vào ảnh.
const SHOT = { style: "nextjs-portal { display: none }" };

const OPEN_MS = 30_000;
const DRAW_MS = 15_000;
// Lâu lâu mở trang mới: để nhận bản web mới, và trả lại bộ nhớ.
const PAGE_LIFE_MS = 10 * 60_000;

export class Painter {
  readonly #webUrl: string;
  #browser: Promise<Browser> | null = null;
  readonly #idle: { page: Page; openedAt: number }[] = [];

  constructor(webUrl: string) {
    this.#webUrl = webUrl;
  }

  /** Vị trí mọi thành phần và các lỗi. Phần phải chụp thành ảnh có thêm `image`, PNG dạng base64. */
  async measure(slide: Slide, files: Files): Promise<Measured> {
    return this.#withPage(async (page) => {
      await draw(page, slide, files, slide.steps.length);
      const measured = await page.evaluate(() => {
        const found = window.slideRenderer?.measure();
        if (!found) throw new Error("trang chưa sẵn sàng");
        return found;
      });
      for (const element of measured.elements) {
        if (element.kind !== "raster" && element.kind !== "sound") continue;
        const [x, y, width, height] = [element.x, element.y, element.w, element.h].map(Number);
        if (!width || !height) continue;
        const clip = { x: x ?? 0, y: y ?? 0, width, height };
        element.image = (await page.screenshot({ ...SHOT, clip })).toString("base64");
      }
      return measured;
    });
  }

  /** PNG của slide khi đã bấm `step` lần. */
  async shoot(slide: Slide, files: Files, step: number): Promise<Buffer> {
    return this.#withPage(async (page) => {
      await draw(page, slide, files, step);
      return page.screenshot(SHOT);
    });
  }

  async close(): Promise<void> {
    const browser = await this.#browser?.catch(() => null);
    this.#browser = null;
    await browser?.close();
  }

  async #withPage<T>(work: (page: Page) => Promise<T>): Promise<T> {
    const page = await this.#takePage();
    let timer: NodeJS.Timeout | undefined;
    try {
      const tooLong = new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new RenderError(504, "took_too_long")), DRAW_MS);
      });
      const result = await Promise.race([work(page.page), tooLong]);
      this.#idle.push(page);
      return result;
    } catch (error) {
      // Trang vừa lỗi có thể đã hỏng, nên bỏ.
      void page.page.close().catch(() => {});
      if (error instanceof RenderError) throw error;
      // Lời lỗi của trang có thể chứa nội dung bài nên không ghi.
      console.error(`vẽ lỗi: ${error instanceof Error ? error.name : "không rõ"}`);
      throw new RenderError(500, "render_failed");
    } finally {
      clearTimeout(timer);
    }
  }

  async #takePage(): Promise<{ page: Page; openedAt: number }> {
    for (let old = this.#idle.pop(); old; old = this.#idle.pop()) {
      if (!old.page.isClosed() && Date.now() - old.openedAt < PAGE_LIFE_MS) return old;
      void old.page.close().catch(() => {});
    }
    const page = await (await this.#launched()).newPage({
      viewport: { width: 1920, height: 1080 },
      deviceScaleFactor: 1,
    });
    try {
      await page.goto(new URL("/render", this.#webUrl).href, { timeout: OPEN_MS });
      await page.waitForFunction(() => window.slideRenderer, null, { timeout: OPEN_MS });
    } catch {
      void page.close().catch(() => {});
      throw new RenderError(503, "web_unavailable");
    }
    return { page, openedAt: Date.now() };
  }

  /** Bật Chromium ở lần đầu cần tới, và bật lại nếu nó chết. */
  #launched(): Promise<Browser> {
    this.#browser ??= chromium
      .launch({ args: ["--font-render-hinting=none", "--disable-lcd-text"] })
      .then((browser) => {
        browser.on("disconnected", () => (this.#browser = null));
        return browser;
      })
      .catch((error: unknown) => {
        this.#browser = null;
        console.error(error);
        throw new RenderError(503, "browser_unavailable");
      });
    return this.#browser;
  }
}

async function draw(page: Page, slide: Slide, files: Files, step: number): Promise<void> {
  await page.evaluate(
    ([slide, files, step]) => window.slideRenderer?.draw(slide, files, step),
    [slide, files, step] as const,
  );
}
