"use client";

import { Card, Notice } from "@core/contract/ui";
import { useLesson } from "../lesson";

// Thẻ C3 cho sửa thông tin bài và đổi tài liệu ở đây.
export default function MaterialPage() {
  const { material } = useLesson().lesson;
  return (
    <>
      <h1>Tài liệu</h1>
      {material ? (
        <Card>
          <h2>{material.name}</h2>
          {material.sections.map((section) => (
            <details key={section.id}>
              <summary>{section.title}</summary>
              <p style={{ whiteSpace: "pre-wrap" }}>{section.text}</p>
            </details>
          ))}
        </Card>
      ) : (
        <Notice>Bài này chưa có tài liệu.</Notice>
      )}
    </>
  );
}
