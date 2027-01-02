import { defineBlock, Rich, Step, Text } from "@core/contract";
import type { ListBlock } from "../../../lib/blocks.gen";

export const listBlock = defineBlock<ListBlock>({
  type: "list",
  label: "Danh sách",
  create: () => ({ lines: [{ id: "a", text: [] }], numbered: false, one_by_one: false }),
  Canvas: ({ data }) => (
    <div role="list" style={{ display: "grid", gap: 20 }}>
      {data.lines.map((line, index) => {
        const row = (
          <div key={line.id} role="listitem" style={{ display: "flex", gap: 20 }}>
            <Text color="primary" bold place={{ flex: "none" }}>
              {data.numbered ? `${index + 1}.` : "•"}
            </Text>
            <Text place={{ flex: 1 }}>
              <Rich runs={line.text} />
            </Text>
          </div>
        );
        return data.one_by_one ? (
          <Step key={line.id} id={line.id}>
            {row}
          </Step>
        ) : (
          row
        );
      })}
    </div>
  ),
});
