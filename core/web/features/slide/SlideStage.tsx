"use client";

import { SLIDE } from "@core/contract/slide";
import { type ComponentProps, useLayoutEffect, useRef, useState } from "react";
import { SlideCanvas } from "./SlideCanvas";

/** Slide co theo bề rộng của chỗ chứa nó. */
export function SlideStage(props: ComponentProps<typeof SlideCanvas>) {
  const stage = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0);

  useLayoutEffect(() => {
    const box = stage.current;
    if (!box) return;
    const measure = () => setScale(box.clientWidth / SLIDE.width);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={stage}
      style={{ overflow: "hidden", width: "100%", aspectRatio: `${SLIDE.width} / ${SLIDE.height}` }}
    >
      {/* Chỉ vẽ khi đã có bề rộng, tức là ở trình duyệt: khối vẽ lỗi trên máy chủ web thì hỏng cả trang. */}
      {scale > 0 && (
        <div style={{ width: SLIDE.width, transform: `scale(${scale})`, transformOrigin: "0 0" }}>
          <SlideCanvas {...props} />
        </div>
      )}
    </div>
  );
}
