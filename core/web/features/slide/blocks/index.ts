import type { AnyBlockView } from "@core/contract";
import { packages } from "../../../generated/packages";
import { listBlock } from "./list";
import { textBlock } from "./text";

const views = new Map(
  [textBlock, listBlock, ...packages.flatMap((item) => item.blocks)].map((view) => [view.type, view]),
);

export function findBlockView(type: string): AnyBlockView | undefined {
  return views.get(type);
}
