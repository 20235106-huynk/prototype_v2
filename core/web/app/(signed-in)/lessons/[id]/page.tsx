import { redirect } from "next/navigation";

export default async function LessonPage({ params }: { params: Promise<{ id: string }> }) {
  redirect(`/lessons/${(await params).id}/material`);
}
