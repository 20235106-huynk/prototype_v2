"use client";

import { Button, Card, Notice } from "@core/contract/ui";
import { useEffect, useRef, useState } from "react";
import { checkSlide, type SlideProblem } from "../../../features/slide/check";
import { SlideStage } from "../../../features/slide/SlideStage";
import type { BlockView, SlideView } from "../../../lib/api.gen";
import type { ListBlock, Run, TextBlock } from "../../../lib/blocks.gen";
import styles from "../../(signed-in)/frame.module.css";

const PICTURE = "00000000-0000-4000-8000-000000000001";
const SOUND = "00000000-0000-4000-8000-000000000002";

const SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"><rect width="640" height="360" fill="#9BC7E8"/><circle cx="500" cy="90" r="50" fill="#F7C948"/><path d="M0 360 L220 130 L380 290 L470 200 L640 360Z" fill="#2F855A"/></svg>`;

/** Một giây tiếng "la", dựng tại chỗ để không phải giữ file âm thanh trong repo. */
function tone(): string {
  const rate = 8000;
  const bytes = new DataView(new ArrayBuffer(44 + rate));
  const write = (at: number, text: string) =>
    [...text].forEach((letter, index) => bytes.setUint8(at + index, letter.charCodeAt(0)));
  write(0, "RIFF");
  bytes.setUint32(4, 36 + rate, true);
  write(8, "WAVEfmt ");
  bytes.setUint32(16, 16, true);
  bytes.setUint16(20, 1, true);
  bytes.setUint16(22, 1, true);
  bytes.setUint32(24, rate, true);
  bytes.setUint32(28, rate, true);
  bytes.setUint16(32, 1, true);
  bytes.setUint16(34, 8, true);
  write(36, "data");
  bytes.setUint32(40, rate, true);
  for (let i = 0; i < rate; i++) {
    bytes.setUint8(44 + i, 128 + 60 * Math.sin((2 * Math.PI * 440 * i) / rate));
  }
  return `data:audio/wav;base64,${btoa(String.fromCharCode(...new Uint8Array(bytes.buffer)))}`;
}

const FILES = { [PICTURE]: `data:image/svg+xml,${encodeURIComponent(SVG)}`, [SOUND]: tone() };

function run(text: string, style: Partial<Run> = {}): Run {
  return { text, bold: false, italic: false, accent: false, language: null, ...style };
}

function block(id: string, zone: string, type: string, data: BlockView["data"]): BlockView {
  return { id, zone, type, data, v: 1, text: "Bản chữ của khối", readable: true };
}

function textBlock(id: string, zone: string, texts: Run[][], size: TextBlock["size"] = "normal") {
  const data: TextBlock = { lines: texts.map((text, i) => ({ id: `l${i}`, text })), size };
  return block(id, zone, "text", data);
}

function listBlock(id: string, zone: string, texts: string[], more: Partial<ListBlock> = {}) {
  const lines = texts.map((text, i) => ({ id: `l${i}`, text: [run(text)] }));
  return block(id, zone, "list", { lines, numbered: false, one_by_one: false, ...more });
}

function slide(layout: SlideView["layout"], title: string, blocks: BlockView[]): SlideView {
  // Ở bài thật, máy chủ tính các bước này.
  const steps = blocks.flatMap(({ id, type, data }) => {
    const items = type === "list" ? (data.one_by_one ? data.lines : []) : data.items;
    return ((items ?? []) as { id: string; kind?: string }[])
      .filter((item) => item.kind !== "word")
      .map((item) => ({ id: `${id}.${item.id}`, answer: false }));
  });
  return {
    id: title,
    rev: 1,
    section_id: null,
    title,
    layout,
    blocks,
    steps,
    notes: "",
    scene: null,
    scene_stale: false,
    trust: "manual",
    hidden_in_video: false,
    has_previous: false,
  };
}

const LONG =
  "Ý này cố tình viết dài để chữ phải xuống dòng, xem cả vùng có cùng thu chữ nhỏ lại cho vừa khung không.";

const SLIDES: SlideView[] = [
  slide("opening", "Quyển truyện nghiêng trên khuỷu tay", [
    textBlock("b1", "main", [[run("Bài mở đầu, "), run("chữ nhấn", { accent: true })]], "large"),
  ]),
  slide("one", "Một vùng: danh sách hiện từng ý", [
    textBlock("b1", "main", [
      [
        run("Chữ thường, "),
        run("chữ đậm, ", { bold: true }),
        run("chữ nghiêng, ", { italic: true }),
        run("đậm nghiêng nhấn", { bold: true, italic: true, accent: true }),
      ],
    ]),
    listBlock("b2", "main", ["Ý thứ nhất", "Ý thứ hai", LONG], { numbered: true, one_by_one: true }),
  ]),
  slide("two", "Hai vùng: bước của khối trái trước, khối phải sau", [
    listBlock("b1", "left", ["Trái một", "Trái hai"], { one_by_one: true }),
    listBlock("b2", "right", ["Phải một", "Phải hai"], { one_by_one: true }),
  ]),
  slide("one", "Mọi thành phần vẽ", [
    block("b1", "main", "sample.card", {
      items: [
        { kind: "word", id: "a", text: "Bấm nút tròn để nghe, bấm bước để hiện đường nối" },
        { kind: "pair", id: "b", left: "Một", right: "Hai", hint: null },
        { kind: "pair", id: "c", left: "Ba", right: "Bốn", hint: null },
      ],
      size: 2,
      picture: PICTURE,
      sound: SOUND,
    }),
  ]),
  slide("summary", "Ký hiệu toán và phiên âm", [
    listBlock("b1", "main", [
      "a ≤ b ≥ c ≠ d, x ∈ A, y ∉ B, A ∩ B ∪ C, A ⊂ B ⊆ C",
      "p ⇒ q ⇔ r, x → ∞, √2 ≈ 1,414, ∑ ∫ ∂ ∆, α β π θ Ω",
      "∠ABC = 90°, a ⊥ b ∥ c, ∀x ∃y ∅ ℝ ℕ, ½ x² H₂O",
      "/θɪŋk/ /ʃiː/ ˈ",
    ]),
  ]),
  slide("picture", "Hình lớn: vùng chữ hẹp thu nhỏ cho vừa", [
    textBlock("b1", "picture", [[run("Khối hình có ở thẻ C6")]]),
    listBlock("b2", "main", [LONG, LONG, LONG, LONG]),
  ]),
  slide("one", "Lỗi: tràn chữ và ký hiệu lạ 🍎", [
    listBlock("b1", "main", Array.from({ length: 12 }, () => LONG + LONG)),
  ]),
  slide("two", "Lỗi: khối hỏng và khối của package đã gỡ", [
    block("b1", "left", "sample.card", { items: null }),
    { ...block("b2", "right", "demo.gone", {}), readable: false },
  ]),
];

export function SlideSamples() {
  return (
    <main className={styles.main}>
      <h1>Thành phần vẽ slide</h1>
      {SLIDES.map((item) => (
        <Sample key={item.id} slide={item} />
      ))}
    </main>
  );
}

function Sample({ slide }: { slide: SlideView }) {
  const [step, setStep] = useState(0);
  const [problems, setProblems] = useState<SlideProblem[]>([]);
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Đợi phông về và vùng chữ thu nhỏ xong.
    const timer = setInterval(() => {
      const drawn = stage.current?.querySelector<HTMLElement>("[data-slide]");
      if (drawn && document.fonts.status === "loaded") setProblems(checkSlide(drawn));
    }, 500);
    return () => clearInterval(timer);
  }, []);

  return (
    <Card>
      <div ref={stage}>
        <SlideStage slide={slide} files={FILES} step={step} />
      </div>
      <p style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <Button look="secondary" disabled={step === 0} onClick={() => setStep(step - 1)}>
          Bước trước
        </Button>
        <Button disabled={step === slide.steps.length} onClick={() => setStep(step + 1)}>
          Bước sau
        </Button>
        Bước {step} trong {slide.steps.length}
      </p>
      {problems.map((problem, index) => (
        <Notice key={index} kind="warning">
          {problem.type} ở vùng {problem.zone}: {problem.text.slice(0, 60)}
        </Notice>
      ))}
    </Card>
  );
}
