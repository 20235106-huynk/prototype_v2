/** Đọc file chữ ngay trong trình duyệt. Thẻ C1 chuyển việc này sang máy chủ cùng PDF và DOCX. */

/** Bằng giới hạn ở `POST /materials/text`. */
export const MAX_TEXT = 200_000;

export type ReadText = { text: string } | { problem: string };

export async function readText(file: Blob): Promise<ReadText> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  // Notepad bản cũ lưu UTF-16, luôn có hai byte đánh dấu ở đầu.
  const utf16 = { "255,254": "utf-16le", "254,255": "utf-16be" }[bytes.subarray(0, 2).join()];
  let text: string;
  try {
    text = new TextDecoder(utf16 ?? "utf-8", { fatal: true }).decode(bytes);
  } catch {
    return {
      problem: "Không đọc được chữ trong file này. Bạn mở file rồi chép chữ dán vào ô bên dưới.",
    };
  }
  if (text.length > MAX_TEXT) {
    return { problem: "File dài quá 200.000 ký tự. Bạn chỉ lấy phần cần dạy." };
  }
  return { text };
}
