"use client";

import { Button, TextField } from "@core/contract/ui";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { ApiError, callApi } from "../../lib/api";
import type { Me } from "../../lib/api.gen";
import styles from "./login.module.css";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await callApi<Me>("POST", "/auth/login", {
        email: form.get("email"),
        password: form.get("password"),
      });
      router.replace("/");
    } catch (reason) {
      if (!(reason instanceof ApiError)) throw reason;
      setError(reason.message);
      setBusy(false);
    }
  }

  return (
    <main className={styles.page}>
      <form className={styles.card} method="post" onSubmit={submit}>
        <h1>Đăng nhập</h1>
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="username"
          required
          maxLength={254}
        />
        <TextField
          label="Mật khẩu"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          maxLength={128}
        />
        <p className={styles.error} role="alert">
          {error}
        </p>
        <Button type="submit" disabled={busy}>
          {busy ? "Đang đăng nhập…" : "Đăng nhập"}
        </Button>
        <p className={styles.help}>Chưa có tài khoản hoặc quên mật khẩu? Bạn liên hệ quản trị viên.</p>
      </form>
    </main>
  );
}
