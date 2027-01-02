"use client";

/**
 * Thành phần vẽ slide (spec/core/03, mục 5). Cùng một bản vẽ dùng cho màn hình, video và
 * PowerPoint: renderer tìm các phần tử có `data-draw` rồi ghi thành đối tượng PowerPoint. Thứ nằm
 * ngoài các thành phần này không có trong file PowerPoint. Kích thước tính theo khung 1920 × 1080.
 *
 * Xếp chỗ bằng thẻ `div` thường với flex hay grid; màu, phông và cỡ chữ thì lấy ở đây.
 */
import {
  type CSSProperties,
  type ReactNode,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { DrawingContext, type Fill, type Ink, SLIDE, type TextSize } from "./design";

/** Chỉ những thuộc tính xếp chỗ. */
export type Place = Pick<
  CSSProperties,
  | "width"
  | "height"
  | "minWidth"
  | "minHeight"
  | "maxWidth"
  | "flex"
  | "alignSelf"
  | "justifySelf"
  | "gridArea"
  | "gridColumn"
  | "gridRow"
  | "margin"
  | "position"
  | "left"
  | "top"
  | "right"
  | "bottom"
>;

type Common = {
  /** Để `Line` nối tới. Không trùng trong một khối. */
  name?: string;
  place?: Place;
};

/** Một ô chữ. */
export function Text({
  size = "normal",
  color = "text",
  bold = false,
  italic = false,
  align = "left",
  language,
  name,
  place,
  children,
}: Common & {
  size?: TextSize;
  color?: Ink;
  bold?: boolean;
  italic?: boolean;
  align?: "left" | "center" | "right";
  /** Ngôn ngữ của chữ, khi khác ngôn ngữ nội dung của bài. */
  language?: string;
  children: ReactNode;
}) {
  const { shrink } = useContext(DrawingContext);
  return (
    <span
      data-draw="text"
      data-name={name}
      lang={language}
      style={{
        display: "block",
        minWidth: 0,
        color: SLIDE.colors[color],
        fontSize: Math.max(SLIDE.min_text, Math.round(SLIDE.text[size] * shrink)),
        fontStyle: italic ? "italic" : "normal",
        fontWeight: bold ? 700 : 400,
        lineHeight: SLIDE.line_height,
        textAlign: align,
        whiteSpace: "pre-wrap",
        ...place,
      }}
    >
      {children}
    </span>
  );
}

/** Đoạn chữ khác kiểu nằm trong một `Text`. */
export function Mark({
  color,
  bold,
  italic,
  language,
  children,
}: {
  color?: Ink;
  bold?: boolean;
  italic?: boolean;
  language?: string;
  children: ReactNode;
}) {
  return (
    <span
      lang={language}
      style={{
        color: color && SLIDE.colors[color],
        fontWeight: bold ? 700 : undefined,
        fontStyle: italic ? "italic" : undefined,
      }}
    >
      {children}
    </span>
  );
}

/** Kiểu `RichText` của máy chủ. */
export type Run = {
  text: string;
  bold: boolean;
  italic: boolean;
  accent: boolean;
  language: string | null;
};

/** Chữ nhiều kiểu, đặt trong `Text`. */
export function Rich({ runs }: { runs: Run[] }) {
  return runs.map((run, index) => (
    <Mark
      key={index}
      bold={run.bold}
      italic={run.italic}
      color={run.accent ? "accent" : undefined}
      language={run.language ?? undefined}
    >
      {run.text}
    </Mark>
  ));
}

/** Khung có nền và viền. Chữ bên trong phải là `Text`. */
export function Shape({
  kind = "round",
  fill = "surface",
  border,
  padding = 24,
  name,
  place,
  children,
}: Common & {
  kind?: "box" | "round" | "ellipse";
  fill?: Fill | "none";
  border?: Ink;
  padding?: number;
  children?: ReactNode;
}) {
  return (
    <div
      data-draw="shape"
      data-kind={kind}
      data-name={name}
      style={{
        boxSizing: "border-box",
        padding,
        background: fill === "none" ? undefined : SLIDE.fills[fill],
        border: border && `3px solid ${SLIDE.colors[border]}`,
        borderRadius: { box: 0, round: 24, ellipse: "50%" }[kind],
        ...place,
      }}
    >
      {children}
    </div>
  );
}

/** Hình đã lưu trong kho. */
export function Picture({
  file,
  alt,
  name,
  place,
}: Common & {
  file: string;
  alt: string;
}) {
  const { files } = useContext(DrawingContext);
  return (
    // Cỡ hình do khối đặt, và ảnh chụp cần đúng file gốc, nên không dùng ảnh tự co của Next.
    <img
      data-draw="picture"
      data-file={file}
      data-name={name}
      src={files[file]}
      alt={alt}
      style={{ display: "block", minWidth: 0, objectFit: "contain", ...place }}
    />
  );
}

type Ends = { x1: number; y1: number; x2: number; y2: number };

/** Hai điểm gần nhau nhất giữa các cạnh của hai khung, ưu tiên nối ngang. */
function joinBoxes(a: DOMRect, b: DOMRect, origin: DOMRect, scale: number): Ends {
  const x = (value: number) => (value - origin.x) / scale;
  const y = (value: number) => (value - origin.y) / scale;
  const middle = (box: DOMRect) => ({ x: box.x + box.width / 2, y: box.y + box.height / 2 });
  const [from, to] = [middle(a), middle(b)];
  if (a.right <= b.left) return { x1: x(a.right), y1: y(from.y), x2: x(b.left), y2: y(to.y) };
  if (b.right <= a.left) return { x1: x(a.left), y1: y(from.y), x2: x(b.right), y2: y(to.y) };
  if (a.bottom <= b.top) return { x1: x(from.x), y1: y(a.bottom), x2: x(to.x), y2: y(b.top) };
  return { x1: x(from.x), y1: y(a.top), x2: x(to.x), y2: y(b.bottom) };
}

/** Đường nối hai thành phần có `name` trong cùng khối. */
export function Line({
  from,
  to,
  color = "primary",
  width = 6,
  arrow = false,
}: {
  from: string;
  to: string;
  color?: Ink;
  width?: number;
  arrow?: boolean;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const [ends, setEnds] = useState<Ends | null>(null);

  // Không có danh sách phụ thuộc: chữ bên cạnh đổi cỡ thì hai đầu cũng dời.
  useLayoutEffect(() => {
    const block = svg.current?.closest<HTMLElement>("[data-block]");
    if (!block) return;
    const find = (name: string) => block.querySelector(`[data-name="${CSS.escape(name)}"]`);
    const [a, b] = [find(from), find(to)];
    const origin = block.getBoundingClientRect();
    const scale = origin.width / block.offsetWidth || 1;
    const next =
      a && b
        ? joinBoxes(a.getBoundingClientRect(), b.getBoundingClientRect(), origin, scale)
        : null;
    setEnds((old) => (near(old, next) ? old : next));
  });

  const head = arrow && ends ? arrowHead(ends, width) : null;
  return (
    <svg
      ref={svg}
      data-draw="line"
      data-arrow={arrow}
      {...(ends && {
        "data-x1": ends.x1,
        "data-y1": ends.y1,
        "data-x2": ends.x2,
        "data-y2": ends.y2,
      })}
      aria-hidden
      style={{
        position: "absolute",
        inset: 0,
        width: "100%",
        height: "100%",
        overflow: "visible",
        pointerEvents: "none",
      }}
    >
      {ends && (
        <line
          x1={ends.x1}
          y1={ends.y1}
          x2={head ? head.x : ends.x2}
          y2={head ? head.y : ends.y2}
          stroke={SLIDE.colors[color]}
          strokeWidth={width}
        />
      )}
      {head && <polygon points={head.points} fill={SLIDE.colors[color]} />}
    </svg>
  );
}

function near(a: Ends | null, b: Ends | null): boolean {
  if (!a || !b) return a === b;
  return (["x1", "y1", "x2", "y2"] as const).every((key) => Math.abs(a[key] - b[key]) < 0.5);
}

/** Mũi tên ở cuối đường, và chỗ thân đường dừng lại để không thò ra khỏi mũi. */
function arrowHead({ x1, y1, x2, y2 }: Ends, width: number) {
  const length = Math.hypot(x2 - x1, y2 - y1) || 1;
  const [dx, dy] = [(x2 - x1) / length, (y2 - y1) / length];
  const [long, half] = [width * 4, width * 1.8];
  const [x, y] = [x2 - dx * long, y2 - dy * long];
  const points = `${x2},${y2} ${x - dy * half},${y + dx * half} ${x + dy * half},${y - dx * half}`;
  return { x, y, points };
}

/** Nút phát âm thanh. Cần nhãn thì đặt một `Text` bên cạnh. */
export function Sound({
  file,
  label,
  start = 0,
  end,
  name,
  place,
}: Common & {
  file: string;
  /** Đọc cho người dùng trình đọc màn hình, ví dụ "Nghe đoạn 1". */
  label: string;
  /** Giây bắt đầu và giây kết thúc trong file. Không có `end` thì phát tới hết. */
  start?: number;
  end?: number;
}) {
  const { files } = useContext(DrawingContext);
  const audio = useRef<HTMLAudioElement>(null);
  const [state, setState] = useState<"idle" | "playing" | "failed">("idle");

  // Chuyển slide thì dừng tiếng: phần tử âm thanh đã rời trang vẫn có thể phát tiếp.
  useEffect(() => {
    const player = audio.current;
    return () => player?.pause();
  }, []);

  async function toggle() {
    const player = audio.current;
    if (!player) return;
    if (!player.paused) return player.pause();
    player.currentTime = start;
    try {
      await player.play();
    } catch (reason) {
      // Bấm dừng trước khi kịp phát thì không phải lỗi.
      if (!(reason instanceof DOMException && reason.name === "AbortError")) setState("failed");
    }
  }

  return (
    <button
      type="button"
      data-draw="sound"
      data-file={file}
      data-start={start}
      data-end={end}
      data-name={name}
      data-state={state}
      aria-label={state === "failed" ? `${label}: không phát được` : label}
      onClick={(event) => {
        // Khi trình chiếu, bấm ra ngoài là sang bước kế.
        event.stopPropagation();
        void toggle();
      }}
      style={{
        flex: "none",
        width: 96,
        height: 96,
        padding: 0,
        border: 0,
        borderRadius: "50%",
        background: SLIDE.colors[state === "failed" ? "danger" : "primary"],
        cursor: "pointer",
        ...place,
      }}
    >
      <svg viewBox="0 0 96 96" width="100%" height="100%" aria-hidden>
        <path fill="#fff" d={ICONS[state]} />
      </svg>
      <audio
        ref={audio}
        src={files[file]}
        preload="auto"
        onPlay={(event) => {
          setState("playing");
          if (end !== undefined) stopAt(event.currentTarget, end);
        }}
        onPause={() => setState("idle")}
        onEnded={() => setState("idle")}
      />
    </button>
  );
}

/** Xem giờ 50 lần mỗi giây: `timeupdate` chỉ báo khoảng 4 lần, dễ lọt tiếng của câu sau. */
function stopAt(player: HTMLAudioElement, end: number) {
  const timer = setInterval(() => {
    if (player.currentTime >= end) player.pause();
    if (player.paused) clearInterval(timer);
  }, 20);
}

const ICONS = {
  idle: "M38 28 L70 48 L38 68 Z",
  playing: "M34 30 H44 V66 H34 Z M52 30 H62 V66 H52 Z",
  failed: "M44 26 H52 V54 H44 Z M44 61 H52 V69 H44 Z",
};

/**
 * Phần hiện ra ở một bước, `id` là mã bước mà máy chủ tính cho khối. Chỗ của nó được giữ sẵn từ
 * đầu, nên bước mới không làm xê dịch phần đã hiện.
 */
export function Step({ id, children }: { id: string; children: ReactNode }) {
  const { block, step, steps } = useContext(DrawingContext);
  const order = steps.indexOf(`${block}.${id}`);
  // Máy chủ chưa biết bước này, ví dụ ý vừa thêm mà chưa lưu: hiện luôn.
  const shown = order < step;
  return (
    <div
      data-step={order < 0 ? "unknown" : order + 1}
      style={{ display: "contents", visibility: shown ? undefined : "hidden" }}
    >
      {children}
    </div>
  );
}

/** Phần được chụp thành một ảnh trong PowerPoint, ví dụ đồ thị hay công thức. */
export function Raster({
  alt,
  name,
  place,
  children,
}: Common & { alt: string; children: ReactNode }) {
  return (
    <div data-draw="raster" data-name={name} role="img" aria-label={alt} style={place}>
      {children}
    </div>
  );
}
