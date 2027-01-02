"use client";

import { Button, Card } from "@core/contract/ui";
import { useState } from "react";
import { SlideStage } from "../../../../../features/slide/SlideStage";
import type { DeckView } from "../../../../../lib/api.gen";
import styles from "./slides.module.css";

/** Xem từng slide ở dạng đã hiện hết. Thẻ C8 thêm sửa, thẻ C10 thêm trình chiếu. */
export function DeckViewer({ deck, files }: { deck: DeckView; files: Record<string, string> }) {
  const [openId, setOpenId] = useState("");
  // Soạn lại cả bộ thì mã slide đổi hết, khi đó về slide đầu.
  const index = Math.max(0, deck.slides.findIndex(({ id }) => id === openId));
  const slide = deck.slides[index];
  if (!slide) return <Card>Bộ slide đang trống.</Card>;
  const go = (to: number) => setOpenId(deck.slides[to]?.id ?? "");

  return (
    <div className={styles.deck}>
      <ol className={styles.slides} aria-label="Danh sách slide">
        {deck.slides.map((item, at) => (
          <li key={item.id}>
            <button
              type="button"
              aria-current={item === slide ? "true" : undefined}
              onClick={() => go(at)}
            >
              {at + 1}. {item.title}
            </button>
          </li>
        ))}
      </ol>
      <div className={styles.stack}>
        <div className={styles.stage}>
          <SlideStage key={slide.id} slide={slide} files={files} step={slide.steps.length} />
        </div>
        <div className={styles.actions}>
          <Button look="secondary" disabled={index === 0} onClick={() => go(index - 1)}>
            Slide trước
          </Button>
          <span>
            Slide {index + 1} trong {deck.slides.length}
          </span>
          <Button
            look="secondary"
            disabled={index === deck.slides.length - 1}
            onClick={() => go(index + 1)}
          >
            Slide sau
          </Button>
        </div>
        {slide.notes && (
          <Card>
            <strong>Ghi chú cho giáo viên</strong>
            <p className={styles.notes}>{slide.notes}</p>
          </Card>
        )}
      </div>
    </div>
  );
}
