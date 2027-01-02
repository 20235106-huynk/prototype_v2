import { notFound } from "next/navigation";
import { Samples } from "./samples";

/** Trang xem thử các thành phần giao diện, chỉ có trên máy lập trình. */
export default function SamplesPage() {
  if (process.env.NODE_ENV === "production") notFound();
  return <Samples />;
}
