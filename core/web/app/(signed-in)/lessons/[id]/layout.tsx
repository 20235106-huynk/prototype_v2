"use client";

import { Notice } from "@core/contract/ui";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";
import { RunBar } from "../../../../features/runs/RunBar";
import { useSession } from "../../../../features/session/session";
import type { LessonView } from "../../../../lib/api.gen";
import styles from "../../frame.module.css";
import { LessonProvider, useLesson } from "./lesson";

const NEEDS_SLIDES = "Bạn cần có slide trước. Bạn sang bước Slide để soạn.";

/** Bốn bước, kèm lý do nếu chưa mở được (spec/core/01, mục 3). */
function steps(lesson: LessonView) {
  const locked = lesson.has_slides ? "" : NEEDS_SLIDES;
  return [
    { path: "material", name: "Tài liệu", locked: "" },
    { path: "slides", name: "Slide", locked: "" },
    { path: "narration", name: "Lời đọc", locked },
    { path: "video", name: "Video", locked },
  ];
}

export default function LessonLayout({ children }: { children: ReactNode }) {
  const { id } = useParams<{ id: string }>();
  return (
    <LessonProvider
      key={id}
      id={id}
      failed={(message) => (
        <main className={styles.main}>
          <Notice kind="error" action={<Link href="/">Về Bài của tôi</Link>}>
            {message}
          </Notice>
        </main>
      )}
    >
      <Frame>{children}</Frame>
    </LessonProvider>
  );
}

function Frame({ children }: { children: ReactNode }) {
  const { lesson, runs, addRun, offline } = useLesson();
  const { me } = useSession();
  const pathname = usePathname();
  const [reason, setReason] = useState("");
  const all = steps(lesson);
  const here = all.find((step) => pathname.endsWith(`/${step.path}`));

  return (
    <>
      <header className={styles.top}>
        <Link href="/">Bài của tôi</Link>
        <strong className={styles.title}>{lesson.title || "Bài chưa đặt tên"}</strong>
        <nav aria-label="Các bước làm bài">
          <ol className={styles.steps}>
            {all.map(({ path, name, locked }, index) => (
              <li key={path}>
                {locked ? (
                  <button
                    type="button"
                    className={styles.step}
                    aria-disabled
                    title={locked}
                    onClick={() => setReason(locked)}
                  >
                    {index + 1}. {name}
                  </button>
                ) : (
                  <Link
                    href={`/lessons/${lesson.id}/${path}`}
                    className={styles.step}
                    aria-current={here?.path === path ? "step" : undefined}
                    onClick={() => setReason("")}
                  >
                    {index + 1}. {name}
                  </Link>
                )}
              </li>
            ))}
          </ol>
        </nav>
        <span className={styles.balance}>{me.credit_balance} credit</span>
      </header>
      <main className={styles.main}>
        {offline && <Notice kind="warning">{offline} Trang đang tự thử lại.</Notice>}
        {reason && !here?.locked && <Notice>{reason}</Notice>}
        <RunBar runs={runs} onStopped={addRun} />
        {here?.locked ? <Notice>{here.locked}</Notice> : children}
      </main>
    </>
  );
}
