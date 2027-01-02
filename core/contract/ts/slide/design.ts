import { createContext } from "react";
import slide from "../../lecture_contract/slide.json" with { type: "json" };

/** Kích thước, màu và cỡ chữ của slide. Máy chủ đọc cùng file này. */
export const SLIDE = slide;

export type Ink = keyof typeof slide.colors;
export type Fill = keyof typeof slide.fills;
export type TextSize = keyof typeof slide.text;

export const FONT = '"Slide Text", "Slide Math", Arial, sans-serif';

/** Thứ core đưa xuống cho các thành phần vẽ. Package không đọc trực tiếp. */
export type Drawing = {
  block: string;
  /** Số bước đã bấm. */
  step: number;
  /** Mã mọi bước của slide, dạng `<khối>.<bước>`, theo thứ tự bấm. */
  steps: string[];
  /** Đường dẫn theo mã file. */
  files: Record<string, string>;
  /** Hệ số thu nhỏ của vùng đang chứa khối. */
  shrink: number;
};

export const DrawingContext = createContext<Drawing>({
  block: "",
  step: 0,
  steps: [],
  files: {},
  shrink: 1,
});
