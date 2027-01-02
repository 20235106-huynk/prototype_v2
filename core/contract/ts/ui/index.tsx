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

export function TextField({
  label,
  hint,
  ...rest
}: Omit<ComponentProps<"input">, "id"> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      <input {...rest} id={id} aria-describedby={hint && `${id}-hint`} />
      {hint && (
        <span id={`${id}-hint`} className={styles.hint}>
          {hint}
        </span>
      )}
    </div>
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
