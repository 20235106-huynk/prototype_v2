/** Câu chữ về một lần chạy. */
import type { RunView } from "../../lib/api.gen.ts";

// Việc riêng của package chưa có tên ở đây; thẻ E1 lấy tên từ bản khai.
const TITLES: Record<string, string> = {
  outline: "Đề xuất dàn ý",
  slides: "Soạn slide",
  rewrite_slide: "Soạn lại một slide",
  image: "Tạo hình",
  narration: "Viết lời đọc",
  preview_voice: "Nghe thử giọng",
  video: "Làm video",
  read_material: "Đọc tài liệu",
};

export function runTitle(run: RunView): string {
  return TITLES[run.kind] ?? "Xử lý bài";
}

export function progressText(run: RunView): string {
  if (run.message) return run.message;
  return run.status === "queued" ? "Đang chờ tới lượt" : "Đang bắt đầu";
}

/** Máy chủ quyết số tiền hoàn lúc nhận lệnh, nên ở đây chỉ nói quy tắc. */
export function stopQuestion(run: RunView): string {
  if (run.cost === 0) return "Phần đang làm dở sẽ bị bỏ. Bài của bạn giữ nguyên như trước.";
  if (run.status === "queued") {
    return `Việc còn đang chờ nên bạn được hoàn ${run.cost} credit. Nếu vừa kịp bắt đầu thì không được hoàn.`;
  }
  return `Việc đã bắt đầu nên bạn không được hoàn ${run.cost} credit. Bài của bạn giữ nguyên như trước.`;
}

export function resultText(run: RunView): string {
  const title = runTitle(run);
  const refund = run.refunded > 0 ? ` Bạn được hoàn ${run.refunded} credit.` : "";
  if (run.status === "completed") {
    return refund ? `${title}: đã xong, có phần không làm được.${refund}` : `${title}: đã xong.`;
  }
  if (run.status === "cancelled") {
    return `${title}: đã dừng.${refund || (run.cost > 0 ? " Lần này không được hoàn credit." : "")}`;
  }
  return `${title}: chưa xong. ${run.error?.message ?? ""}${refund}`;
}
