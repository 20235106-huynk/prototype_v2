import { notFound } from "next/navigation";
import { SlideSamples } from "./samples";

/** Trang xem thử các thành phần vẽ slide, chỉ có trên máy lập trình. */
export default function SlideSamplesPage() {
  if (process.env.NODE_ENV === "production") notFound();
  return <SlideSamples />;
}
