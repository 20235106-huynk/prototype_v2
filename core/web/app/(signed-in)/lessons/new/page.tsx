"use client";

import { Button, Card, Notice, SelectField, TextArea, TextField } from "@core/contract/ui";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ChangeEvent, type FormEvent, useState } from "react";
import { MAX_TEXT, readText } from "../../../../features/lessons/readText";
import { useSession } from "../../../../features/session/session";
import { callApi, errorText } from "../../../../lib/api";
import type { LessonItem, MaterialView } from "../../../../lib/api.gen";
import frame from "../../frame.module.css";
import styles from "./new.module.css";

// Thẻ C3 thay trang này bằng màn hình Tài liệu, có tùy chọn của package và bản nháp tự lưu.
export default function NewLessonPage() {
  const { me, subjects } = useSession();
  const router = useRouter();
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState("");
  const [subjectId, setSubjectId] = useState(subjects[0]?.id);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const subject = subjects.find((item) => item.id === subjectId);

  async function pick(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    const read = await readText(file);
    setError("problem" in read ? read.problem : "");
    if ("problem" in read) return;
    setText(read.text);
    setFileName(file.name);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const title = form.get("title");
      const material = await callApi<MaterialView>("POST", "/materials/text", {
        name: fileName || title,
        text,
      });
      const lesson = await callApi<LessonItem>("POST", "/lessons", {
        material_id: material.id,
        package: subjectId,
        lesson_type: form.get("lesson_type"),
        title,
        grade: form.get("grade"),
        minutes: Number(form.get("minutes")),
      });
      router.push(`/lessons/${lesson.id}/slides`);
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }

  return (
    <>
      <header className={frame.top}>
        <Link href="/">Bài của tôi</Link>
        <strong className={frame.title}>Tạo bài mới</strong>
        <span className={frame.balance}>{me.credit_balance} credit</span>
      </header>
      <main className={frame.main}>
        <h1>Tài liệu</h1>
        {subject ? (
          <Card>
            <form className={styles.form} onSubmit={submit}>
              <TextField
                label="Chọn file chữ"
                hint="File TXT hoặc MD. Chữ trong file sẽ hiện ở ô bên dưới."
                type="file"
                accept=".txt,.md,text/plain,text/markdown"
                onChange={pick}
              />
              <TextArea
                label="Nội dung tài liệu"
                hint="Dán chữ cần dạy vào đây. Dòng bắt đầu bằng dấu # là tiêu đề của một mục."
                rows={12}
                required
                maxLength={MAX_TEXT}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
              <TextField label="Tên bài" name="title" required maxLength={300} />
              <div className={styles.row}>
                <SelectField
                  label="Môn"
                  value={subjectId}
                  onChange={(event) => setSubjectId(event.target.value)}
                >
                  {subjects.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectField>
                <SelectField label="Loại tiết" name="lesson_type">
                  {subject.lesson_types.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectField>
                <TextField label="Lớp" name="grade" required maxLength={50} />
                <TextField
                  label="Số phút"
                  name="minutes"
                  type="number"
                  required
                  min={5}
                  max={300}
                  defaultValue={35}
                />
              </div>
              {error && <Notice kind="error">{error}</Notice>}
              <div>
                <Button type="submit" disabled={busy}>
                  {busy ? "Đang lưu…" : "Lưu và sang bước Slide"}
                </Button>
              </div>
            </form>
          </Card>
        ) : (
          <Notice kind="warning">
            Chưa có môn nào được cài nên chưa tạo bài được. Bạn liên hệ quản trị viên.
          </Notice>
        )}
      </main>
    </>
  );
}
