"use client";

import { useEffect, useState } from "react";
import { createPortal, flushSync } from "react-dom";
import { measureSlide } from "../../features/slide/measure";
import { SlideCanvas } from "../../features/slide/SlideCanvas";
import type { SlideView } from "../../lib/api.gen";

type Shown = { slide: SlideView; files: Record<string, string>; step: number; turn: number };

/**
 * Trang trống để renderer vẽ slide rồi đo và chụp. Trang không tự lấy dữ liệu, ai mở cũng chỉ thấy
 * nền trắng. Renderer gọi `window.slideRenderer` (core/renderer/src/painter.ts).
 */
export default function RenderPage() {
  const [shown, setShown] = useState<Shown | null>(null);

  useEffect(() => {
    let turn = 0;
    const find = () => document.querySelector<HTMLElement>("[data-slide]");

    async function draw(slide: SlideView, files: Record<string, string>, step: number) {
      // `turn` làm khóa: lần nào cũng vẽ lại từ đầu, nên kết quả không phụ thuộc slide trước.
      flushSync(() => setShown({ slide, files, step, turn: ++turn }));
      const images = [...document.querySelectorAll("img")];
      // Hình hỏng thì `decode` ném lỗi; phần soát sẽ báo, ở đây chỉ cần biết đã tải xong.
      await Promise.allSettled(images.map((image) => image.decode()));
      // Hai khung hình: chữ thu nhỏ cho vừa và đường nối tính lại sau khi hình về.
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
      if (!find()) throw new Error("không vẽ được slide");
    }

    function measure() {
      const slide = find();
      if (!slide) throw new Error("chưa vẽ slide nào");
      return measureSlide(slide);
    }

    async function start() {
      // Tải sẵn mọi phông của slide, để không lần vẽ nào phải đợi hay đổi chữ giữa chừng.
      const fonts = [...document.fonts].filter((font) => font.family.includes("Slide"));
      await Promise.all(fonts.map((font) => font.load()));
      Object.assign(window, { slideRenderer: { draw, measure } });
    }
    void start();
  }, []);

  if (!shown) return null;
  // Đặt thẳng vào body, để góc trên trái của slide trùng góc trang.
  return createPortal(
    <div key={shown.turn} style={{ position: "absolute", inset: 0 }}>
      <SlideCanvas slide={shown.slide} files={shown.files} step={shown.step} />
    </div>,
    document.body,
  );
}
