"use client";

/** Người đang đăng nhập, số dư và các môn đang chạy. Chưa đăng nhập thì chuyển về trang đăng nhập. */
import { Button, Notice } from "@core/contract/ui";
import { useRouter } from "next/navigation";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { ApiError, callApi, errorText } from "../../lib/api";
import type { Me, PackageView } from "../../lib/api.gen";

type Session = {
  me: Me;
  subjects: PackageView[];
  /** Đọc lại số dư. */
  refresh: () => void;
  logOut: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession phải nằm trong SessionProvider");
  return session;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [subjects, setSubjects] = useState<PackageView[] | null>(null);
  const [error, setError] = useState("");

  const fail = useCallback(
    (reason: unknown) => {
      if (reason instanceof ApiError && reason.status === 401) router.replace("/login");
      else setError(errorText(reason));
    },
    [router],
  );
  const refresh = useCallback(() => {
    setError("");
    callApi<Me>("GET", "/me").then(setMe, fail);
  }, [fail]);
  const load = useCallback(() => {
    refresh();
    callApi<PackageView[]>("GET", "/packages").then(setSubjects, fail);
  }, [refresh, fail]);
  useEffect(load, [load]);

  async function logOut() {
    try {
      await callApi<void>("POST", "/auth/logout");
      router.replace("/login");
    } catch (reason) {
      fail(reason);
    }
  }

  return (
    <>
      {error && (
        <Notice kind="error" action={<Button look="secondary" onClick={load}>Thử lại</Button>}>
          {error}
        </Notice>
      )}
      {me && subjects && (
        <SessionContext value={{ me, subjects, refresh, logOut }}>{children}</SessionContext>
      )}
    </>
  );
}
