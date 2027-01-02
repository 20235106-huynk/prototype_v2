/** Hợp đồng: phần công khai duy nhất của core mà giao diện của package được gọi. */
import type { ComponentType } from "react";

export type { Fill, Ink, TextSize } from "./slide/design";
export { Line, Mark, Picture, Raster, Rich, Shape, Sound, Step, Text } from "./slide/draw";
export type { Place, Run } from "./slide/draw";

/** Phần web của một khối slide. Cùng tên với phần máy chủ. Thẻ C6 thêm `Editor`. */
export type BlockView<Data> = {
  type: string;
  /** Tên trong menu Thêm. */
  label: string;
  /** Dữ liệu của khối mới khi giáo viên bấm Thêm. */
  create: () => Data;
  /** Vẽ bằng các thành phần ở dưới. Phần hiện sau khi bấm thì bọc trong `Step`. */
  Canvas: ComponentType<{ data: Data }>;
};

/** Khối sau khi đăng ký: core không biết kiểu dữ liệu bên trong. */
export type AnyBlockView = BlockView<unknown>;

export type PackageView = {
  id: string;
  blocks: AnyBlockView[];
};

/**
 * Kiểm kiểu lúc viết rồi giấu kiểu đi. Máy chủ đã kiểm dữ liệu bằng `Model` của khối,
 * nên lúc vẽ không kiểm lại.
 */
export function defineBlock<Data>(block: BlockView<Data>): AnyBlockView {
  return block as AnyBlockView;
}

export function definePackage(view: PackageView): PackageView {
  return view;
}
