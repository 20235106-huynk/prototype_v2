"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, callApi, type Me } from "../lib/api";

// Trang tạm để thử đăng nhập. Thẻ A6 thay bằng khung web thật.
export default function HomePage() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    callApi<Me>("GET", "/me").then(setMe, (reason: unknown) => {
      if (reason instanceof ApiError && reason.status === 401) router.replace("/login");
      else setError(reason instanceof ApiError ? reason.message : "Trang gặp lỗi. Bạn tải lại trang.");
    });
  }, [router]);

  async function logOut() {
    try {
      await callApi<void>("POST", "/auth/logout");
      router.replace("/login");
    } catch (reason) {
      if (!(reason instanceof ApiError)) throw reason;
      setError(reason.message);
    }
  }

  return (
    <main style={{ padding: 24 }}>
      <h1>Bài của tôi</h1>
      {error && <p role="alert">{error}</p>}
      {me && (
        <>
          <p>
            Xin chào {me.name}. Bạn còn {me.credit_balance} credit.
          </p>
          <p>Chưa có môn nào được cài.</p>
          <button type="button" onClick={logOut}>
            Đăng xuất
          </button>
        </>
      )}
    </main>
  );
}
