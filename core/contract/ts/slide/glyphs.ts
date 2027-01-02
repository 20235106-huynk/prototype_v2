import glyphs from "../../lecture_contract/glyphs.json" with { type: "json" };

function has(ranges: number[][], code: number): boolean {
  return ranges.some(([first = 0, last = 0]) => first <= code && code <= last);
}

/** Các ký hiệu trong chữ mà không phông nào của slide có, mỗi ký hiệu một lần. */
export function missingGlyphs(text: string): string[] {
  const missing = [...new Set(text)].filter((sign) => {
    // Xuống dòng và các dấu không hiện hình thì không cần phông.
    if (/[\s\p{Cf}]/u.test(sign)) return false;
    const code = sign.codePointAt(0) ?? 0;
    return !has(glyphs.text, code) && !has(glyphs.math, code);
  });
  return missing;
}
