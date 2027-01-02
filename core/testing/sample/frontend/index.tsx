"use client";

import { defineBlock, definePackage } from "@core/contract";
import type { Card } from "./types.gen";

export default definePackage({
  id: "sample",
  blocks: [
    defineBlock<Card>({
      type: "sample.card",
      label: "Thẻ mẫu",
      create: () => ({ items: [{ kind: "word", id: "a", text: "Chữ mẫu" }], size: 1 }),
      Canvas: ({ data }) => (
        <ul>
          {data.items.map((item) => (
            <li key={item.id}>{item.kind === "word" ? item.text : `${item.left}: ${item.right}`}</li>
          ))}
        </ul>
      ),
    }),
  ],
});
