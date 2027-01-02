import assert from "node:assert/strict";
import { test } from "node:test";
import { MAX_TEXT, readText } from "./readText.ts";

test("đọc UTF-8 và UTF-16, bỏ dấu đánh dấu ở đầu", async () => {
  const text = "Nước quanh ta";
  assert.deepEqual(await readText(new Blob([text])), { text });
  assert.deepEqual(await readText(new Blob(["\uFEFF", text])), { text });
  const utf16 = new Uint8Array(Buffer.from(`\uFEFF${text}`, "utf16le"));
  assert.deepEqual(await readText(new Blob([utf16])), { text });
  const swapped = new Uint8Array(Buffer.from(utf16).swap16());
  assert.deepEqual(await readText(new Blob([swapped])), { text });
});

test("file không phải chữ hoặc quá dài thì báo", async () => {
  assert("problem" in (await readText(new Blob([new Uint8Array([0xd0, 0xcf, 0x11, 0xe0])]))));
  assert("problem" in (await readText(new Blob(["a".repeat(MAX_TEXT + 1)]))));
});
