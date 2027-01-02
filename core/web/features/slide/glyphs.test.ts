import assert from "node:assert/strict";
import test from "node:test";
import { missingGlyphs } from "../../../contract/ts/slide/glyphs.ts";

const VOWELS = "aăâeêioôơuưy";
const TONES = ["", "\u0300", "\u0301", "\u0303", "\u0309", "\u0323"];

test("đủ chữ tiếng Việt, gõ liền hay gõ rời dấu", () => {
  const letters = [...VOWELS].flatMap((vowel) => TONES.map((tone) => vowel + tone)).join("") + "đ";
  for (const form of ["NFC", "NFD"]) {
    const text = (letters + letters.toUpperCase()).normalize(form);
    assert.deepEqual(missingGlyphs(text), []);
  }
});

test("đủ ký hiệu toán và phiên âm", () => {
  const signs = "≤ ≥ ≠ ≈ ∈ ∉ ⊂ ⊆ ∩ ∪ ∅ ∀ ∃ ⇒ ⇔ → ∞ √ ∑ ∫ ∂ ∠ ⊥ ∥ ° ± × ÷ α β π Ω ℝ ℕ ½ x² H₂O △ θɪŋk ʃiː ˈ";
  assert.deepEqual(missingGlyphs(signs), []);
});

test("báo ký hiệu không phông nào có, bỏ qua dấu không hiện hình", () => {
  assert.deepEqual(missingGlyphs("Quả táo 🍎🍎 và chữ 漢\n\t\u00a0\u200b"), ["🍎", "漢"]);
});
