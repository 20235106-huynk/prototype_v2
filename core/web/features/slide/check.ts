/** Soát một slide đã vẽ trên trang. Màn hình sửa và renderer dùng chung. */
import { missingGlyphs, SLIDE } from "@core/contract/slide";

export type SlideProblem = {
  type:
    | "overflow"
    // Không phông nào của slide có ký hiệu này.
    | "missing_glyph"
    | "small_text"
    // Chữ nằm ngoài `Text` và `Raster`, nên không có trong file PowerPoint.
    | "not_drawn"
    // Không tải được hình.
    | "missing_file"
    // Khối vẽ một bước mà máy chủ không biết.
    | "unknown_step"
    // Khối chỉ hiện được bản chữ.
    | "plain";
  /** Vùng của bố cục, hoặc `title`. */
  zone: string;
  block: string | null;
  /** Chữ hoặc ký hiệu có lỗi. */
  text: string;
};

/** Vùng và các khung, ô chữ trong vùng có nội dung tràn ra ngoài. */
export function overflowing(zone: HTMLElement): HTMLElement[] {
  const boxes = zone.querySelectorAll<HTMLElement>('[data-draw="text"], [data-draw="shape"]');
  // Trình duyệt làm tròn hai số này, nên lệch 1 px chưa phải là tràn.
  return [zone, ...boxes].filter(
    (box) =>
      box.scrollWidth > box.clientWidth + 1 || box.scrollHeight > box.clientHeight + 1,
  );
}

/** Gọi khi phông đã tải xong (`document.fonts.ready`). */
export function checkSlide(slide: HTMLElement): SlideProblem[] {
  const problems: SlideProblem[] = [];
  const report = (type: SlideProblem["type"], at: Element, text: string) => {
    problems.push({
      type,
      zone: at.closest<HTMLElement>("[data-zone]")?.dataset.zone ?? "",
      block: at.closest<HTMLElement>("[data-block]")?.dataset.block ?? null,
      text,
    });
  };

  for (const zone of slide.querySelectorAll<HTMLElement>("[data-zone]")) {
    for (const box of overflowing(zone)) report("overflow", box, box.textContent ?? "");
  }
  for (const image of slide.querySelectorAll<HTMLImageElement>('img[data-draw="picture"]')) {
    if (image.complete && !image.naturalWidth) report("missing_file", image, image.alt);
  }
  for (const box of slide.querySelectorAll("[data-plain]")) {
    report("plain", box, box.textContent ?? "");
  }
  for (const box of slide.querySelectorAll('[data-step="unknown"]')) {
    report("unknown_step", box, box.textContent ?? "");
  }

  const texts = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const text = texts.currentNode.textContent ?? "";
    const parent = texts.currentNode.parentElement;
    if (!parent || !text.trim() || parent.closest('[data-draw="raster"]')) continue;
    if (!parent.closest('[data-draw="text"]')) report("not_drawn", parent, text);
    if (parseFloat(getComputedStyle(parent).fontSize) < SLIDE.min_text) {
      report("small_text", parent, text);
    }
    const missing = missingGlyphs(text);
    if (missing.length) report("missing_glyph", parent, missing.join(" "));
  }
  return problems;
}
