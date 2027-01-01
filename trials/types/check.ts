import type { Slide } from "./core";
import type { SampleBlock } from "./sample";

type Item = SampleBlock["items"][number];

// Thu hẹp theo `kind` phải ra đúng kiểu con.
export function seconds(item: Item): number {
  switch (item.kind) {
    case "say": return item.text.length;
    case "clip": return item.end - item.start + item.file.file_id.length;
    case "pause": return item.seconds;
    default: { const never: never = item; return never; }
  }
}

export function read(slide: Slide): number {
  const data = slide.blocks[0]!.data;
  // @ts-expect-error data ở cấp slide là unknown, chưa thu hẹp thì không đọc được
  data.items;
  return (data as SampleBlock).items.map(seconds).length;
}

// @ts-expect-error câu đọc không có `seconds`
export const wrong: Item = { kind: "say", id: "a", text: "x", spoken: null, seconds: 1 };
// @ts-expect-error mức 4 không có
export const level: SampleBlock = { items: [], level: 4 };
