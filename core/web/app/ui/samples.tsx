"use client";

import { Button, Card, Notice, TextField } from "@core/contract/ui";
import { useState } from "react";
import { useCostConfirm } from "../../features/cost-confirm/useCostConfirm";
import { packages } from "../../generated/packages";
import { RunBar } from "../../features/runs/RunBar";
import { ApiError } from "../../lib/api";
import type { RunView } from "../../lib/api.gen";
import styles from "../(signed-in)/frame.module.css";

const RUN: RunView = {
  id: "1",
  lesson_id: "1",
  kind: "slides",
  status: "running",
  progress: 40,
  message: "Đang soạn phần 2 trong 5",
  cost: 10,
  refunded: 0,
  error: null,
  created_at: "2027-01-01T00:00:00Z",
  finished_at: null,
};
const RUNS: RunView[] = [
  RUN,
  { ...RUN, id: "2", kind: "video", status: "queued", progress: 0, message: "", cost: 15 },
  { ...RUN, id: "3", kind: "image", status: "completed", cost: 6, refunded: 2 },
  {
    ...RUN,
    id: "4",
    status: "failed",
    refunded: 10,
    error: { code: "took_too_long", message: "Việc này chạy quá lâu nên đã dừng. Bạn thử lại sau." },
  },
];

export function Samples() {
  const [runs, setRuns] = useState(RUNS);
  const [answer, setAnswer] = useState("");
  const { runPaid, costDialog } = useCostConfirm(12);

  async function stopRun(run: RunView): Promise<RunView> {
    return { ...run, status: "cancelled", refunded: run.status === "queued" ? run.cost : 0 };
  }

  async function pay(cost: number, realCost = cost) {
    const agreed = await runPaid({
      title: "Soạn cả bộ slide",
      cost,
      start: async (shown) => {
        if (shown !== realCost) throw new ApiError(409, "cost_changed", "", { cost: realCost });
      },
    });
    setAnswer(agreed ? "Đã chạy" : "Đã hủy");
  }

  return (
    <main className={styles.main}>
      <h1>Thành phần giao diện</h1>
      <Card>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          <Button onClick={() => pay(10)}>Soạn slide · 10 credit</Button>
          <Button look="secondary" onClick={() => pay(0, 1)}>
            Vừa hết lượt miễn phí
          </Button>
          <Button look="secondary" onClick={() => pay(20)}>
            Không đủ credit
          </Button>
          <Button disabled>Đang khóa</Button>
          <span role="status">{answer}</span>
        </div>
      </Card>
      <TextField label="Tên bài" hint="Học sinh thấy tên này khi xem video." defaultValue="Bài 1" />
      <Notice>Thông tin</Notice>
      <Notice kind="warning">Cần chú ý</Notice>
      <RunBar
        runs={runs}
        stopRun={stopRun}
        onStopped={(run) => setRuns(runs.map((old) => (old.id === run.id ? run : old)))}
      />
      {packages.flatMap(({ blocks }) =>
        blocks.map(({ type, label, create, Canvas }) => (
          <Card key={type}>
            <h2>{label}</h2>
            <Canvas data={create()} step={0} />
          </Card>
        )),
      )}
      {costDialog}
    </main>
  );
}
