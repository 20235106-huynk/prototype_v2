"use client";

/** Nút mở một việc AI, luôn ghi giá. */
import { Button, Notice } from "@core/contract/ui";
import { type ReactNode, useState } from "react";
import { useCostConfirm } from "../../../../features/cost-confirm/useCostConfirm";
import { hasEnded } from "../../../../features/runs/watch";
import { useSession } from "../../../../features/session/session";
import { callApi, errorText } from "../../../../lib/api";
import type { RunView } from "../../../../lib/api.gen";
import { useLesson } from "./lesson";

export function RunButton({
  kind,
  title,
  look,
  confirm,
}: {
  kind: string;
  title: string;
  look?: "primary" | "secondary";
  /** Việc thay nội dung đang có: nói rõ điều đó và hỏi trước khi chạy. */
  confirm?: ReactNode;
}) {
  const { lesson, runs, costs, addRun } = useLesson();
  const { me } = useSession();
  const { runPaid, costDialog } = useCostConfirm(me.credit_balance);
  const [error, setError] = useState("");
  const [opening, setOpening] = useState(false);
  const price = costs[kind];
  const cost = price && price.free_left > 0 ? 0 : price?.cost;
  const busy = runs.some((run) => !hasEnded(run));

  async function open(shownCost: number) {
    setError("");
    setOpening(true);
    try {
      await runPaid({
        title,
        cost: shownCost,
        details: confirm,
        shownOnButton: !confirm,
        start: async (expected_cost, request_id) =>
          addRun(
            await callApi<RunView>("POST", `/lessons/${lesson.id}/runs`, {
              kind,
              expected_cost,
              request_id,
            }),
          ),
      });
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setOpening(false);
    }
  }

  return (
    <div>
      <Button
        look={look}
        disabled={cost === undefined || busy || opening || Boolean(price?.unavailable)}
        onClick={() => cost !== undefined && open(cost)}
      >
        {title}
        {cost !== undefined && ` · ${cost > 0 ? `${cost} credit` : "miễn phí"}`}
      </Button>
      {price?.unavailable && <p>{price.unavailable}</p>}
      {error && <Notice kind="error">{error}</Notice>}
      {costDialog}
    </div>
  );
}
