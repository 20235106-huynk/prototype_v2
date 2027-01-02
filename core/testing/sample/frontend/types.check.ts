/** Chỉ để `tsc` kiểm: kiểu sinh từ máy chủ phải chặn được các cách dùng sai này. */
import type { Card } from "./types.gen";

type Item = Card["items"][number];

export function size(item: Item): number {
  switch (item.kind) {
    case "word":
      return item.text.length;
    case "pair":
      return item.left.length + (item.hint?.length ?? 0);
    default: {
      const never: never = item;
      return never;
    }
  }
}

// @ts-expect-error chữ không có `left`
export const wrongField: Item = { kind: "word", id: "a", text: "x", left: "y" };
// @ts-expect-error cỡ 4 không có
export const wrongSize: Card = { items: [], size: 4, picture: null, sound: null };
// @ts-expect-error máy chủ luôn trả đủ trường, nên `hint` không bỏ được
export const missingField: Item = { kind: "pair", id: "a", left: "x", right: "y" };
