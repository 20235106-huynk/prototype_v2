"use client";

/** Luồng chung cho việc tốn credit: hỏi phí, giáo viên đồng ý, rồi mới chạy. */
import { Button, Dialog } from "@core/contract/ui";
import { type ReactNode, useState } from "react";
import { ApiError } from "../../lib/api";

export type PaidAction = {
  title: string;
  cost: number;
  details?: ReactNode;
  /** Nút đã ghi đúng giá này: bấm nút là đồng ý, chỉ hỏi khi giá vừa đổi. */
  shownOnButton?: boolean;
  /** `requestId` giữ nguyên trong cả lần bấm, nên gửi lại không bị trừ hai lần. */
  start: (cost: number, requestId: string) => Promise<unknown>;
};

type Question = { action: PaidAction; cost: number; answer: (agreed: boolean) => void };

export function useCostConfirm(balance: number) {
  const [question, setQuestion] = useState<Question | null>(null);

  function ask(action: PaidAction, cost: number) {
    return new Promise<boolean>((resolve) => {
      function answer(agreed: boolean) {
        setQuestion(null);
        resolve(agreed);
      }
      setQuestion({ action, cost, answer });
    });
  }

  /** Trả false khi giáo viên không đồng ý. Lỗi khác thì ném lại cho nơi gọi hiện. */
  async function runPaid(action: PaidAction): Promise<boolean> {
    const requestId = crypto.randomUUID();
    let cost = action.cost;
    let mustAsk = cost > 0 && !action.shownOnButton;
    for (;;) {
      if (mustAsk && !(await ask(action, cost))) return false;
      try {
        await action.start(cost, requestId);
        return true;
      } catch (reason) {
        // Giá đổi sau khi trang đã mở, ví dụ vừa hết lượt miễn phí. Chưa trừ gì, nên hỏi lại.
        if (!(reason instanceof ApiError) || reason.code !== "cost_changed") throw reason;
        const next = Number(reason.details.cost);
        if (next === cost) throw reason;
        cost = next;
        mustAsk = true;
      }
    }
  }

  const costDialog = question && (
    <Dialog
      title={question.action.title}
      onClose={() => question.answer(false)}
      actions={
        <>
          <Button look="secondary" onClick={() => question.answer(false)}>
            Hủy
          </Button>
          <Button disabled={question.cost > balance} onClick={() => question.answer(true)}>
            {question.cost > 0 ? `Đồng ý, trừ ${question.cost} credit` : "Đồng ý, không mất credit"}
          </Button>
        </>
      }
    >
      <p>
        Việc này trừ <strong>{question.cost} credit</strong>. Bạn đang có {balance} credit.
      </p>
      {question.cost > balance ? (
        <p>Bạn chưa đủ credit. Bạn liên hệ quản trị viên để được cấp thêm.</p>
      ) : (
        <p>Nếu hệ thống làm lỗi, bạn được hoàn lại.</p>
      )}
      {question.action.details}
    </Dialog>
  );

  return { runPaid, costDialog };
}
