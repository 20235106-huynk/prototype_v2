"use client";

import { Button, Card, Notice } from "@core/contract/ui";
import { useEffect, useRef, useState } from "react";
import { checkSlide, type SlideProblem } from "../../../features/slide/check";
import { SlideStage } from "../../../features/slide/SlideStage";
import type { SlideView } from "../../../lib/api.gen";
import { FILES, SAMPLES } from "../../../../testing/slides";
import styles from "../../(signed-in)/frame.module.css";

export function SlideSamples() {
  return (
    <main className={styles.main}>
      <h1>Thành phần vẽ slide</h1>
      {SAMPLES.map(({ slide }) => (
        <Sample key={slide.id} slide={slide} />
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
