"use client";

import { Button, Card, Notice } from "@core/contract/ui";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useSession } from "../../features/session/session";
import { callApi, errorText } from "../../lib/api";
import type { LessonItem, PageLessonItem } from "../../lib/api.gen";
import styles from "./frame.module.css";

// Thẻ C3 thêm tìm, nhân bản và xóa.
export default function HomePage() {
  const { me, subjects, logOut } = useSession();
  const [lessons, setLessons] = useState<LessonItem[] | null>(null);
  const [more, setMore] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async (cursor: string | null) => {
    setError("");
    try {
      const query = cursor ? `?cursor=${encodeURIComponent(cursor)}` : "";
      const page = await callApi<PageLessonItem>("GET", `/lessons${query}`);
      setLessons((shown) => [...((cursor && shown) || []), ...page.items]);
      setMore(page.next_cursor);
    } catch (reason) {
      setError(errorText(reason));
    }
  }, []);
  useEffect(() => void load(null), [load]);

  return (
    <>
      <header className={styles.top}>
        <strong className={styles.title}>AI Lecture Studio</strong>
        <span>{me.name}</span>
        <span className={styles.balance}>{me.credit_balance} credit</span>
        <Button look="secondary" onClick={logOut}>
          Đăng xuất
        </Button>
      </header>
      <main className={styles.main}>
        <div className={styles.heading}>
          <h1>Bài của tôi</h1>
          {subjects.length > 0 && (
            <Link href="/lessons/new" className={styles.mainLink}>
              Tạo bài mới
            </Link>
          )}
        </div>
        {subjects.length === 0 && (
          <Notice kind="warning">
            Chưa có môn nào được cài nên chưa tạo bài được. Bạn liên hệ quản trị viên.
          </Notice>
        )}
        {error && <Notice kind="error">{error}</Notice>}
        {lessons?.length === 0 && <Card>Bạn chưa có bài nào.</Card>}
        {lessons && lessons.length > 0 && (
          <ul className={styles.list}>
            {lessons.map((lesson) => (
              <li key={lesson.id}>
                <Link href={`/lessons/${lesson.id}`}>{lesson.title || "Bài chưa đặt tên"}</Link>
                {lesson.grade && <span>Lớp {lesson.grade}</span>}
                <span>{new Date(lesson.created_at).toLocaleDateString("vi-VN")}</span>
              </li>
            ))}
          </ul>
        )}
        {more && (
          <div>
            <Button look="secondary" onClick={() => load(more)}>
              Xem thêm
            </Button>
          </div>
        )}
      </main>
    </>
  );
}
