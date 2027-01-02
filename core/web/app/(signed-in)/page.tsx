"use client";

import { Button, Card, Notice } from "@core/contract/ui";
import { useSession } from "../../features/session/session";
import styles from "./frame.module.css";

// Thẻ C6 thêm danh sách bài, tìm, tạo, nhân bản và xóa.
export default function HomePage() {
  const { me, subjects, logOut } = useSession();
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
        <h1>Bài của tôi</h1>
        {subjects.length === 0 ? (
          <Notice kind="warning">
            Chưa có môn nào được cài nên chưa tạo bài được. Bạn liên hệ quản trị viên.
          </Notice>
        ) : (
          <Card>
            Danh sách bài đang được làm. Môn dạy được:{" "}
            {subjects.map((subject) => subject.name).join(", ")}.
          </Card>
        )}
      </main>
    </>
  );
}
