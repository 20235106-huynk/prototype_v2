/**
 * Trọn luồng bằng trình duyệt với AI giả (spec/core/09, mục 1). Mỗi thẻ thêm một bước thì nối vào đây.
 *
 * Cần PostgreSQL của máy lập trình và web đang chạy ở cổng 3010 với package giả, LECTURE_DEV_API
 * trỏ về cổng 8010. Bài thử tự bật API và worker trên một cơ sở dữ liệu riêng.
 */
import assert from "node:assert/strict";
import { type ChildProcess, execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { type Browser, chromium, type Page } from "playwright-core";

const WEB = "http://localhost:3010";
const API = fileURLToPath(new URL("../../api/", import.meta.url));
const SHOTS = fileURLToPath(new URL(".failed/", import.meta.url));
const DATABASE = new URL(
  process.env.LECTURE_DATABASE_URL ?? "postgresql+psycopg://lecture:lecture@localhost:5433/x",
);
DATABASE.pathname = "/lecture_test_e2e";

const TEXT = `# Nước quanh ta
Nước có ở sông, hồ và biển. Nước cũng có trong không khí.

# Ba thể của nước
Nước có thể ở thể rắn, lỏng và khí.`;

const running: ChildProcess[] = [];
let browser: Browser;
let page: Page;

function start(command: string, ...args: string[]): void {
  const env = { ...process.env, LECTURE_DATABASE_URL: DATABASE.href };
  // Không có khóa nào thì mọi model đều là bản giả.
  delete (env as NodeJS.ProcessEnv).LECTURE_AI_KEY;
  delete (env as NodeJS.ProcessEnv).LECTURE_VAST_KEY;
  running.push(spawn(`${API}.venv/bin/${command}`, args, { cwd: API, env, stdio: "inherit" }));
}

async function waitFor(url: string): Promise<void> {
  for (let tries = 0; tries < 60; tries++) {
    const response = await fetch(url).catch(() => null);
    if (response?.ok) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`${url} không trả lời`);
}

before(async () => {
  const env = { ...process.env, TEST_PART: "_e2e" };
  execFileSync(`${API}.venv/bin/python`, ["-m", "tests.e2e"], { cwd: API, env, stdio: "inherit" });
  start("uvicorn", "lecture_core.app:create_app", "--factory", "--port", "8010", "--log-level", "warning", "--timeout-graceful-shutdown", "2");
  start("lecture-core", "worker");
  await waitFor(`${WEB}/api/v1/health`);
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 1280, height: 720 }, locale: "vi-VN" });
  page.setDefaultTimeout(20_000);
});

after(async () => {
  await browser?.close();
  for (const child of running) {
    if (child.exitCode !== null) continue;
    child.kill("SIGTERM");
    await once(child, "exit");
  }
});

test("từ đăng nhập tới thấy slide", async () => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  try {
    await walk();
  } catch (error) {
    await page.screenshot({ path: `${SHOTS}loi.png`, fullPage: true });
    throw error;
  }
  assert.deepEqual(errors, []);
});

async function walk(): Promise<void> {
  await page.goto(WEB);
  await page.getByLabel("Email").fill("co.lan@example.com");
  await page.getByLabel("Mật khẩu").fill("mat-khau-dung");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await page.getByText("Bạn chưa có bài nào.").waitFor();

  await page.getByRole("link", { name: "Tạo bài mới" }).click();
  await page.getByLabel("Chọn file chữ").setInputFiles({
    name: "nuoc.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(TEXT),
  });
  await page.getByLabel("Tên bài").fill("Nước và sự sống");
  await page.getByLabel("Lớp").fill("4");
  await page.getByRole("button", { name: "Lưu và sang bước Slide" }).click();

  await page.getByRole("button", { name: "Đề xuất dàn ý · miễn phí" }).click();
  await page.getByText("Lấy từ: Nước quanh ta").first().waitFor();
  await page.getByRole("heading", { name: "4. Vận dụng" }).waitFor();

  await page.getByRole("button", { name: "Duyệt và soạn slide · 10 credit" }).click();
  const slide = page.locator("[data-slide]");
  await slide.getByText("Nước và sự sống").waitFor();
  await page.getByText("90 credit").waitFor();
  const sideways = await page.evaluate("document.documentElement.scrollWidth > innerWidth");
  assert.equal(sideways, false, "trang bị tràn ngang");
  const list = page.getByRole("list", { name: "Danh sách slide" });
  await list.getByRole("button", { name: "Ba thể của nước" }).first().click();
  await slide.getByText("Nước có thể ở thể rắn, lỏng và khí.").waitFor();

  // Tải lại trang thì bài vẫn còn, và có trong danh sách.
  await page.reload();
  await slide.getByText("Nước và sự sống").waitFor();
  await page.getByRole("link", { name: "Bài của tôi" }).click();
  await page.getByRole("link", { name: "Nước và sự sống" }).waitFor();
}
