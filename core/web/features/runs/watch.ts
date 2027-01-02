/**
 * Theo dõi các lần chạy của một bài qua kênh tiến độ. Kênh hỏng thì hỏi máy chủ mỗi 3 giây, đồng
 * thời thử mở lại kênh (spec/core/08, mục 4).
 *
 * Không dùng việc tự nối lại của EventSource: nó bỏ cuộc khi máy chủ trả lỗi, và lúc đang nối thì
 * không cho biết gì.
 */
import type { LessonRuns, RunView } from "../../lib/api.gen.ts";

export const POLL_MS = 3000;

const ENDED = new Set(["completed", "failed", "cancelled"]);

export function hasEnded(run: RunView): boolean {
  return ENDED.has(run.status);
}

/** Phần của EventSource được dùng, để test thay bằng bản giả. */
export type Channel = {
  addEventListener(name: string, listener: (event: { data: string }) => void): void;
  close(): void;
};

export type Source = {
  openChannel(): Channel;
  readActivity(): Promise<LessonRuns>;
  readRun(id: string): Promise<RunView>;
};

export type Listener = {
  /** Đủ mọi lần chạy đang hoạt động, và những lần kết thúc trong lúc trang đang mở. */
  onRuns(runs: RunView[]): void;
  onVersion(contentVersion: number): void;
  /** Lỗi khi hỏi máy chủ; null là đã liên lạc lại được. */
  onError(reason: unknown): void;
};

export function watchRuns(source: Source, listener: Listener): { add(run: RunView): void; stop(): void } {
  const runs = new Map<string, RunView>();
  let channel: Channel | null = null;
  let live = false;
  let stopped = false;
  let asking = false;
  let version: number | null = null;

  function publish() {
    listener.onRuns([...runs.values()].sort((a, b) => a.created_at.localeCompare(b.created_at)));
  }

  function put(run: RunView) {
    const known = runs.get(run.id);
    // Câu trả lời về muộn không được làm sống lại việc đã kết thúc.
    if (known && hasEnded(known) && !hasEnded(run)) return;
    runs.set(run.id, run);
  }

  function putVersion(next: number) {
    if (next !== version) listener.onVersion(next);
    version = next;
  }

  async function putActivity(activity: LessonRuns) {
    for (const run of activity.runs) put(run);
    const active = new Set(activity.runs.map((run) => run.id));
    // Việc kết thúc lúc mất kênh không còn trong danh sách, nên phải hỏi riêng kết quả.
    const missed = [...runs.values()].filter((run) => !hasEnded(run) && !active.has(run.id));
    for (const run of await Promise.all(missed.map((item) => source.readRun(item.id)))) put(run);
    if (stopped) return;
    publish();
    putVersion(activity.content_version);
    listener.onError(null);
  }

  async function ask() {
    if (asking) return;
    asking = true;
    try {
      const activity = await source.readActivity();
      if (!stopped) await putActivity(activity);
    } catch (reason) {
      if (!stopped) listener.onError(reason);
    } finally {
      asking = false;
    }
  }

  function open() {
    const current = source.openChannel();
    channel = current;
    current.addEventListener("snapshot", ({ data }) => {
      live = true;
      putActivity(JSON.parse(data)).catch(listener.onError);
    });
    current.addEventListener("run", ({ data }) => {
      put(JSON.parse(data));
      publish();
    });
    current.addEventListener("lesson", ({ data }) => putVersion(JSON.parse(data).content_version));
    current.addEventListener("error", () => {
      current.close();
      if (channel === current) channel = null;
      live = false;
    });
  }

  const timer = setInterval(() => {
    if (live) return;
    if (!channel) open();
    void ask();
  }, POLL_MS);
  open();

  return {
    /** Lần chạy vừa mở hoặc vừa dừng, lấy từ câu trả lời của máy chủ, không đợi kênh báo. */
    add(run) {
      put(run);
      publish();
    },
    stop() {
      stopped = true;
      clearInterval(timer);
      channel?.close();
    },
  };
}
