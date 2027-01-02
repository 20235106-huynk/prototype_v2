"use client";

import { Card } from "@core/contract/ui";
import { useSession } from "../../../../../features/session/session";
import type { Outline } from "../../../../../lib/api.gen";
import { useLesson } from "../lesson";
import styles from "./slides.module.css";

/** Dàn ý để đọc. Thẻ C4 thêm sửa, thêm, bớt và đổi thứ tự. */
export function OutlineList({ outline }: { outline: Outline }) {
  const { lesson } = useLesson();
  const { subjects } = useSession();
  const subject = subjects.find(({ id }) => id === lesson.package);
  const type = subject?.lesson_types.find(({ id }) => id === lesson.lesson_type);
  const activities = new Map(type?.activities.map(({ id, name }) => [id, name]));
  const sources = new Map(lesson.material?.sections.map(({ id, title }) => [id, title]));

  return (
    <ol className={styles.outline}>
      {outline.sections.map((section, index) => (
        <li key={section.id}>
          <Card>
            <h2>
              {index + 1}. {section.name}
            </h2>
            <p>
              {[activities.get(section.activity), `${section.minutes} phút`]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <ul>
              {section.goals.map((goal, at) => (
                <li key={at}>{goal}</li>
              ))}
            </ul>
            <p className={styles.muted}>
              {section.sources.length > 0
                ? `Lấy từ: ${section.sources.map((code) => sources.get(code) ?? code).join("; ")}`
                : "Phần này không lấy từ mục nào của tài liệu."}
            </p>
          </Card>
        </li>
      ))}
    </ol>
  );
}
