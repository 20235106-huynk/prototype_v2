/** Đo vị trí mọi thành phần của một slide vẽ ở đúng cỡ 1920 × 1080, để ghi thành PowerPoint. */
import { checkSlide, type SlideProblem } from "./check";

type Box = { x: number; y: number; w: number; h: number };

type TextRun = {
  text: string;
  color: string;
  size: number;
  bold: boolean;
  italic: boolean;
  language: string | null;
};

export type Element = {
  block: string | null;
  /** Hiện ra sau lần bấm thứ mấy; 0 là hiện ngay. */
  step: number;
} & (
  | (Box & { kind: "text"; runs: TextRun[]; align: string; line_height: number; lines: number })
  | (Box & { kind: "shape"; form: string; fill: string; border: string; line: number; radius: number })
  | (Box & { kind: "picture"; file: string; alt: string })
  | (Box & { kind: "sound"; file: string; start: number; end: number | null; label: string })
  | (Box & { kind: "raster"; alt: string })
  | { kind: "line"; x1: number; y1: number; x2: number; y2: number; color: string; width: number; arrow: boolean }
);

export type MeasuredSlide = {
  id: string;
  problems: SlideProblem[];
  /** Thứ sau nằm đè lên thứ trước. */
  elements: Element[];
};

export function measureSlide(slide: HTMLElement): MeasuredSlide {
  const drawn = [...slide.querySelectorAll<HTMLElement>("[data-draw]")];
  // Thứ nằm trong phần chụp thành ảnh đã có trong ảnh đó.
  const outside = drawn.filter((item) => !item.parentElement?.closest('[data-draw="raster"]'));
  return {
    id: slide.dataset.slide ?? "",
    problems: checkSlide(slide),
    elements: outside.flatMap((item) => measure(item, slide.getBoundingClientRect()) ?? []),
  };
}

function measure(item: HTMLElement, origin: DOMRect): Element | null {
  const { left, top, width: w, height: h } = item.getBoundingClientRect();
  const data = item.dataset;
  const common = {
    block: item.closest<HTMLElement>("[data-block]")?.dataset.block ?? null,
    step: Number(item.closest<HTMLElement>("[data-step]")?.dataset.step) || 0,
  };
  const box = { ...common, x: left - origin.left, y: top - origin.top, w, h };
  const style = getComputedStyle(item);
  switch (data.draw) {
    case "text": {
      const runs = textRuns(item);
      if (!runs.length) return null;
      const line_height = parseFloat(style.lineHeight);
      const lines = Math.round(h / line_height);
      return { ...box, kind: "text", runs, align: style.textAlign, line_height, lines };
    }
    case "shape":
      return {
        ...box,
        kind: "shape",
        form: data.kind ?? "",
        fill: style.backgroundColor,
        border: style.borderTopColor,
        line: parseFloat(style.borderTopWidth),
        radius: parseFloat(style.borderTopLeftRadius),
      };
    case "picture": {
      const image = item as HTMLImageElement;
      // Ảnh hỏng thì không có gì để ghi; phần soát đã báo.
      if (!image.naturalWidth) return null;
      return { ...fitted(box, image), kind: "picture", file: data.file ?? "", alt: image.alt };
    }
    case "sound":
      return {
        ...box,
        kind: "sound",
        file: data.file ?? "",
        start: Number(data.start),
        end: data.end === undefined ? null : Number(data.end),
        label: item.ariaLabel ?? "",
      };
    case "raster":
      return { ...box, kind: "raster", alt: item.ariaLabel ?? "" };
    case "line": {
      // Không thấy một trong hai đầu thì đường không được vẽ.
      const line = item.querySelector("line");
      if (!line || data.x1 === undefined) return null;
      const [dx, dy] = [box.x, box.y];
      return {
        ...common,
        kind: "line",
        x1: Number(data.x1) + dx,
        y1: Number(data.y1) + dy,
        x2: Number(data.x2) + dx,
        y2: Number(data.y2) + dy,
        color: getComputedStyle(line).stroke,
        width: Number(line.getAttribute("stroke-width")),
        arrow: data.arrow === "true",
      };
    }
    default:
      return null;
  }
}

/** Phần hình nhìn thấy: hình giữ tỷ lệ nên thường không lấp đầy khung của nó. */
function fitted<T extends Box>(box: T, image: HTMLImageElement): T {
  const scale = Math.min(box.w / image.naturalWidth, box.h / image.naturalHeight);
  const [w, h] = [image.naturalWidth * scale, image.naturalHeight * scale];
  return { ...box, x: box.x + (box.w - w) / 2, y: box.y + (box.h - h) / 2, w, h };
}

function textRuns(item: HTMLElement): TextRun[] {
  const runs: TextRun[] = [];
  const texts = document.createTreeWalker(item, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const parent = texts.currentNode.parentElement;
    const text = texts.currentNode.textContent;
    if (!parent || !text) continue;
    const style = getComputedStyle(parent);
    const language = parent.closest<HTMLElement>("[lang]");
    runs.push({
      text,
      color: style.color,
      size: parseFloat(style.fontSize),
      bold: Number(style.fontWeight) >= 600,
      italic: style.fontStyle === "italic",
      language: language && item.contains(language) ? language.lang : null,
    });
  }
  return runs;
}
