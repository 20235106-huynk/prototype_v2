"use client";

import { Card, Notice } from "@core/contract/ui";
import { useLesson } from "../lesson";
import { RunButton } from "../RunButton";
import { DeckViewer } from "./DeckViewer";
import { OutlineList } from "./OutlineList";
import styles from "./slides.module.css";

export default function SlidesPage() {
  const { lesson } = useLesson();
  const { outline, deck } = lesson;

  if (!outline && !deck) {
    return (
      <>
        <h1>Slide</h1>
        <Card>
          <p>
            AI đọc tài liệu rồi đề xuất các phần của tiết dạy. Bạn xem và duyệt trước khi AI soạn
            slide.
          </p>
          {lesson.material ? (
            <RunButton kind="outline" title="Đề xuất dàn ý" />
          ) : (
            <Notice>Bài này chưa có tài liệu.</Notice>
          )}
        </Card>
      </>
    );
  }

  const outlineAgain = (
    <RunButton
      kind="outline"
      title="Đề xuất lại dàn ý"
      look="secondary"
      confirm={<p>Dàn ý mới thay dàn ý đang có. Slide đã soạn giữ nguyên.</p>}
    />
  );
  return (
    <>
      <h1>Slide</h1>
      {lesson.outline_stale && (
        <Notice kind="warning">Thông tin bài đã đổi sau khi có dàn ý này.</Notice>
      )}
      {deck?.stale && (
        <Notice kind="warning">Dàn ý đã đổi sau khi có bộ slide này.</Notice>
      )}
      {deck ? (
        <>
          <DeckViewer deck={deck} files={lesson.files} />
          {outline && (
            <details>
              <summary className={styles.summary}>Dàn ý của bài</summary>
              <div className={styles.stack}>
                <OutlineList outline={outline} />
                <div className={styles.actions}>
                  {outlineAgain}
                  <RunButton
                    kind="slides"
                    title="Soạn lại cả bộ slide"
                    look="secondary"
                    confirm={<p>Bộ slide mới thay bộ đang có.</p>}
                  />
                </div>
              </div>
            </details>
          )}
        </>
      ) : (
        outline && (
          <>
            <p className={styles.intro}>
              Đây là dàn ý AI đề xuất. Bạn xem đã ổn chưa rồi bấm duyệt để AI soạn slide.
            </p>
            <OutlineList outline={outline} />
            <div className={styles.actions}>
              <RunButton kind="slides" title="Duyệt và soạn slide" />
              {outlineAgain}
            </div>
          </>
        )
      )}
    </>
  );
}
