"use client";

/** Bài đang mở và các lần chạy của nó, dùng chung cho bốn màn hình. */
import { createContext, type ReactNode, useContext, useEffect, useRef, useState } from "react";
import { useSession } from "../../../../features/session/session";
import { hasEnded, watchRuns } from "../../../../features/runs/watch";
import { callApi, errorText } from "../../../../lib/api";
import type { Cost, LessonRuns, LessonView, RunView } from "../../../../lib/api.gen";

type OpenLesson = {
  lesson: LessonView;
  runs: RunView[];
  /** Giá của từng loại việc. Rỗng khi chưa tải xong. */
  costs: Partial<Record<string, Cost>>;
  /** Hiện ngay lần chạy vừa mở hoặc vừa dừng. */
  addRun: (run: RunView) => void;
  /** Không liên lạc được với máy chủ; trang vẫn tự thử lại. */
  offline: string;
};

const LessonContext = createContext<OpenLesson | null>(null);

export function useLesson(): OpenLesson {
  const lesson = useContext(LessonContext);
  if (!lesson) throw new Error("useLesson phải nằm trong LessonProvider");
  return lesson;
}

export function LessonProvider({
  id,
  children,
  failed,
}: {
  id: string;
  children: ReactNode;
  failed: (message: string) => ReactNode;
}) {
  const { refresh } = useSession();
  const [lesson, setLesson] = useState<LessonView | null>(null);
  const [runs, setRuns] = useState<RunView[]>([]);
  const [costs, setCosts] = useState<OpenLesson["costs"]>({});
  const [error, setError] = useState("");
  const [offline, setOffline] = useState("");
  const watching = useRef<ReturnType<typeof watchRuns> | null>(null);

  useEffect(() => {
    const path = `/lessons/${encodeURIComponent(id)}`;
    let current = true;
    function load() {
      callApi<LessonView>("GET", path).then(
        (found) => current && setLesson(found),
        (reason: unknown) => current && setError(errorText(reason)),
      );
    }
    const watch = watchRuns(
      {
        openChannel: () => new EventSource(`/api/v1${path}/events`),
        readActivity: () => callApi<LessonRuns>("GET", `${path}/runs`),
        readRun: (runId) => callApi<RunView>("GET", `/runs/${runId}`),
      },
      {
        onRuns: setRuns,
        // Kênh báo số bản ngay khi mở, nên đây cũng là chỗ tải bài lần đầu.
        onVersion: load,
        onError: (reason) => setOffline(reason ? errorText(reason) : ""),
      },
    );
    watching.current = watch;
    load();
    return () => {
      current = false;
      watch.stop();
    };
  }, [id]);

  // Mở việc thì bị trừ, kết thúc thì có thể được hoàn. Lượt miễn phí còn lại cũng đổi theo.
  const credits = runs.map((run) => `${run.id}${hasEnded(run)}`).join();
  useEffect(() => {
    if (credits) refresh();
    let current = true;
    callApi<Cost[]>("GET", `/lessons/${encodeURIComponent(id)}/costs`).then(
      (found) => current && setCosts(Object.fromEntries(found.map((cost) => [cost.kind, cost]))),
      // Kênh tiến độ đã báo khi mất liên lạc; chưa có giá thì nút vẫn khóa.
      () => {},
    );
    return () => {
      current = false;
    };
  }, [id, credits, refresh]);

  if (error && !lesson) return failed(error);
  if (!lesson) return null;
  const addRun = (run: RunView) => watching.current?.add(run);
  return <LessonContext value={{ lesson, runs, costs, addRun, offline }}>{children}</LessonContext>;
}
