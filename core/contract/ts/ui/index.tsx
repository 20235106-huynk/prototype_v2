"use client";

/**
 * Thành phần giao diện dùng chung, để core và package trông như nhau (spec/core/07, mục 10).
 * Cần thêm loại nào thì thêm ở đây, trong thẻ đầu tiên dùng tới nó.
 */
import { type ComponentProps, type ReactNode, useEffect, useId, useRef } from "react";
import styles from "./ui.module.css";

export function Button({
  look = "primary",
  className = "",
  ...rest
}: ComponentProps<"button"> & { look?: "primary" | "secondary" | "danger" }) {
  return <button type="button" {...rest} className={`${styles.button} ${styles[look]} ${className}`} />;
}

/** Nhãn, ô nhập và lời gợi ý. */
function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: (ids: { id: string; "aria-describedby"?: string }) => ReactNode;
}) {
  const id = useId();
  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-describedby": hint && `${id}-hint` })}
      {hint && (
        <span id={`${id}-hint`} className={styles.hint}>
          {hint}
        </span>
      )}
    </div>
  );
}

type Labelled<Tag extends "input" | "textarea" | "select"> = Omit<ComponentProps<Tag>, "id"> & {
  label: string;
  hint?: string;
};

export function TextField({ label, hint, ...rest }: Labelled<"input">) {
  return (
    <Field label={label} hint={hint}>
      {(ids) => <input {...rest} {...ids} />}
    </Field>
  );
}

export function TextArea({ label, hint, ...rest }: Labelled<"textarea">) {
  return (
    <Field label={label} hint={hint}>
      {(ids) => <textarea {...rest} {...ids} />}
    </Field>
  );
}

/** `children` là các thẻ `option`. */
export function SelectField({ label, hint, ...rest }: Labelled<"select">) {
  return (
    <Field label={label} hint={hint}>
      {(ids) => <select {...rest} {...ids} />}
    </Field>
  );
}

export function Card({ children }: { children: ReactNode }) {
  return <section className={styles.card}>{children}</section>;
}

/** Lỗi được trình đọc màn hình đọc ngay; loại khác thì đọc khi rảnh. */
export function Notice({
  kind = "info",
  children,
  action,
}: {
  kind?: "info" | "success" | "warning" | "error";
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className={`${styles.notice} ${styles[kind]}`} role={kind === "error" ? "alert" : "status"}>
      <div>{children}</div>
      {action}
    </div>
  );
}

export function Progress({ percent, label }: { percent: number; label: string }) {
  return (
    <div
      className={styles.progress}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
    >
      <div style={{ width: `${percent}%` }} />
    </div>
  );
}

/** Hộp thoại chặn phần còn lại của trang. Bấm Esc là `onClose`. */
export function Dialog({
  title,
  children,
  actions,
  onClose,
}: {
  title: string;
  children: ReactNode;
  actions: ReactNode;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => dialog.current?.showModal(), []);
  return (
    <dialog
      ref={dialog}
      className={styles.dialog}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <h2 id={titleId}>{title}</h2>
      {children}
      <div className={styles.actions}>{actions}</div>
    </dialog>
  );
}
