import { defineBlock, Rich, Text } from "@core/contract";
import type { TextBlock } from "../../../lib/blocks.gen";

export const textBlock = defineBlock<TextBlock>({
  type: "text",
  label: "Đoạn chữ",
  create: () => ({ lines: [{ id: "a", text: [] }], size: "normal" }),
  Canvas: ({ data }) => (
    <div style={{ display: "grid", gap: 20 }}>
      {data.lines.map((line) => (
        <Text key={line.id} size={data.size}>
          <Rich runs={line.text} />
        </Text>
      ))}
    </div>
  ),
});
