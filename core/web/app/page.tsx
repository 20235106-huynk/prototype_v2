"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { packages } from "../generated/packages";
import { ApiError, callApi } from "../lib/api";
import type { Me, PackageView } from "../lib/api.gen";

// Trang tạm để thử đăng nhập. Thẻ A6 thay bằng khung web thật.
export default function HomePage() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [subjects, setSubjects] = useState<PackageView[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = Promise.all([
      callApi<Me>("GET", "/me"),
      callApi<PackageView[]>("GET", "/packages"),
    ]);
    load.then(
      ([account, list]) => {
        setMe(account);
        setSubjects(list);
      },
      (reason: unknown) => {
        if (reason instanceof ApiError && reason.status === 401) router.replace("/login");
        else setError(reason instanceof ApiError ? reason.message : "Trang gặp lỗi. Bạn tải lại trang.");
      },
    );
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
          {subjects.length === 0 && <p>Chưa có môn nào được cài.</p>}
          {subjects.map((subject) => (
            <Subject key={subject.id} subject={subject} />
          ))}
          <button type="button" onClick={logOut}>
            Đăng xuất
          </button>
        </>
      )}
    </main>
  );
}

/** Tên môn lấy từ máy chủ, khối vẽ bằng phần web của package: thấy cả hai là hai bên đã khớp. */
function Subject({ subject }: { subject: PackageView }) {
  const blocks = packages.find((item) => item.id === subject.id)?.blocks ?? [];
  return (
    <section>
      <h2>{subject.name}</h2>
      {blocks.map(({ type, label, create, Canvas }) => (
        <figure key={type}>
          <figcaption>{label}</figcaption>
          <Canvas data={create()} step={0} />
        </figure>
      ))}
    </section>
  );
}
