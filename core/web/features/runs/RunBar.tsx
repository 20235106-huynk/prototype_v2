"use client";

/** Thanh báo việc đang chạy, hiện ở mọi màn hình của bài. */
import { Button, Dialog, Notice, Progress } from "@core/contract/ui";
import { useState } from "react";
import { ApiError, callApi } from "../../lib/api";
import type { RunView } from "../../lib/api.gen";
import { progressText, resultText, runTitle, stopQuestion } from "./messages";
import styles from "./runs.module.css";
import { hasEnded } from "./watch";

export function RunBar({
  runs,
  onStopped,
  stopRun = (run) => callApi<RunView>("POST", `/runs/${run.id}/cancel`),
}: {
  runs: RunView[];
  onStopped: (run: RunView) => void;
  stopRun?: (run: RunView) => Promise<RunView>;
}) {
  const [asking, setAsking] = useState<string | null>(null);
  const [stopping, setStopping] = useState(false);
  const [hidden, setHidden] = useState<string[]>([]);
  const [error, setError] = useState("");
  // Việc có thể tự xong trong lúc hộp hỏi đang mở; khi đó hộp tự đóng.
  const asked = runs.find((run) => run.id === asking && !hasEnded(run));

  async function stop(run: RunView) {
    setStopping(true);
    setError("");
    try {
      onStopped(await stopRun(run));
    } catch (reason) {
      if (!(reason instanceof ApiError)) throw reason;
      setError(reason.message);
    } finally {
      setStopping(false);
      setAsking(null);
    }
  }

  return (
    <div className={styles.runs}>
      {error && <Notice kind="error">{error}</Notice>}
      {runs
        .filter((run) => !hidden.includes(run.id))
        .map((run) =>
          hasEnded(run) ? (
            <Notice
              key={run.id}
              kind={run.status === "failed" ? "error" : run.status === "completed" ? "success" : "info"}
              action={
                <Button look="secondary" onClick={() => setHidden([...hidden, run.id])}>
                  Đóng
                </Button>
              }
            >
              {resultText(run)}
            </Notice>
          ) : (
            <section key={run.id} className={styles.run} aria-label={runTitle(run)}>
              <div className={styles.text}>
                <strong>{runTitle(run)}</strong>
                <span>
                  {progressText(run)} · {run.progress}%
                </span>
                <Progress percent={run.progress} label={runTitle(run)} />
              </div>
              <Button look="danger" onClick={() => setAsking(run.id)}>
                Dừng
              </Button>
            </section>
          ),
        )}
      {asked && (
        <Dialog
          title={`Dừng việc “${runTitle(asked)}”?`}
          onClose={() => setAsking(null)}
          actions={
            <>
              <Button look="secondary" onClick={() => setAsking(null)}>
                Làm tiếp
              </Button>
              <Button look="danger" disabled={stopping} onClick={() => stop(asked)}>
                {stopping ? "Đang dừng…" : "Dừng"}
              </Button>
            </>
          }
        >
          <p>{stopQuestion(asked)}</p>
        </Dialog>
      )}
    </div>
  );
}
