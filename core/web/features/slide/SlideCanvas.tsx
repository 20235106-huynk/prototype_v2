"use client";

import { Text } from "@core/contract";
import { type Drawing, DrawingContext, FONT, SLIDE } from "@core/contract/slide";
import {
  Component,
  type ComponentProps,
  type ReactNode,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import type { BlockView, SlideView } from "../../lib/api.gen";
import { findBlockView } from "./blocks";
import { overflowing } from "./check";

type Frame = { x: number; y: number; w: number; h: number };

/** Một slide ở khung 1920 × 1080, khi đã bấm `step` lần. Màn hình, video và PowerPoint dùng chung. */
export function SlideCanvas({
  slide,
  files,
  step,
}: {
  slide: SlideView;
  files: Record<string, string>;
  step: number;
}) {
  const layout = SLIDE.layouts[slide.layout];
  const zones: [string, Frame][] = Object.entries(layout.zones);
  const drawing = { block: "", step, steps: slide.steps.map(({ id }) => id), files, shrink: 1 };
  return (
    <div
      data-slide={slide.id}
      style={{
        position: "relative",
        overflow: "hidden",
        width: SLIDE.width,
        height: SLIDE.height,
        background: SLIDE.fills[layout.fill as keyof typeof SLIDE.fills],
        fontFamily: FONT,
      }}
    >
      <DrawingContext value={drawing}>
        <Zone name="title" frame={layout.title} content={slide} justify="center">
          <Text
            size={layout.title.size as ComponentProps<typeof Text>["size"]}
            align={layout.title.align as ComponentProps<typeof Text>["align"]}
            color="primary"
            bold
          >
            {slide.title}
          </Text>
        </Zone>
        {zones.map(([zone, frame]) => (
          <Zone key={zone} name={zone} frame={frame} content={slide}>
            {slide.blocks
              .filter((block) => block.zone === zone)
              .map((block) => (
                <DrawnBlock key={block.id} block={block} />
              ))}
          </Zone>
        ))}
      </DrawingContext>
    </div>
  );
}

/** Một vùng của bố cục. Nội dung không vừa thì cả vùng cùng thu chữ nhỏ lại, từng nấc một. */
function Zone({
  name,
  frame,
  content,
  justify,
  children,
}: {
  name: string;
  frame: Frame;
  /** Đổi thì tính lại cỡ chữ từ đầu. */
  content: unknown;
  justify?: "center";
  children: ReactNode;
}) {
  const zone = useRef<HTMLDivElement>(null);
  const drawing = useContext(DrawingContext);
  const [fit, setFit] = useState({ content, level: 0 });
  if (fit.content !== content) setFit({ content, level: 0 });
  const shrink = SLIDE.shrink[fit.level] ?? 1;

  useLayoutEffect(() => {
    if (fit.level + 1 < SLIDE.shrink.length && zone.current && overflowing(zone.current).length) {
      setFit((old) => ({ ...old, level: old.level + 1 }));
    }
  }, [fit]);

  // Phông hay hình về sau lần vẽ đầu thì chỗ trống đổi.
  useEffect(() => {
    const again = () => setFit((old) => ({ ...old, level: 0 }));
    const box = zone.current;
    document.fonts.addEventListener("loadingdone", again);
    // Sự kiện `load` của hình không nổi lên, nên bắt ở chiều đi xuống.
    box?.addEventListener("load", again, true);
    return () => {
      document.fonts.removeEventListener("loadingdone", again);
      box?.removeEventListener("load", again, true);
    };
  }, []);

  return (
    <div
      ref={zone}
      data-zone={name}
      data-level={fit.level}
      style={{
        position: "absolute",
        left: frame.x,
        top: frame.y,
        width: frame.w,
        height: frame.h,
        display: "flex",
        flexDirection: "column",
        justifyContent: justify,
        gap: SLIDE.gap * shrink,
      }}
    >
      <DrawingContext value={{ ...drawing, shrink }}>{children}</DrawingContext>
    </div>
  );
}

function DrawnBlock({ block }: { block: BlockView }) {
  const drawing = useContext(DrawingContext);
  const view = block.readable ? findBlockView(block.type) : undefined;
  const text = <PlainBlock text={block.text} />;
  const inside: Drawing = { ...drawing, block: block.id };
  return (
    <div data-block={block.id} style={{ position: "relative", flex: "none" }}>
      <DrawingContext value={inside}>
        {view ? (
          <BlockGuard data={block.data} fallback={text}>
            <view.Canvas data={block.data} />
          </BlockGuard>
        ) : (
          text
        )}
      </DrawingContext>
    </div>
  );
}

/** Bản chữ, khi thiếu package, dữ liệu hỏng, hoặc khối vẽ lỗi. */
function PlainBlock({ text }: { text: string }) {
  return (
    <div data-plain>
      <Text>{text}</Text>
    </div>
  );
}

/** Khối vẽ lỗi thì chỉ khối đó hiện bản chữ. Dữ liệu đổi thì thử vẽ lại. */
class BlockGuard extends Component<
  { data: unknown; fallback: ReactNode; children: ReactNode },
  { failed: unknown }
> {
  state = { failed: undefined };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidUpdate(old: { data: unknown }) {
    if (this.state.failed && old.data !== this.props.data) this.setState({ failed: undefined });
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}
