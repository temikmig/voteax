import type { Metadata } from "next";
import { ProjectorPoll } from "@/features/live-poll";

export const metadata: Metadata = {
  title: "Опрос — Из зала",
  description: "Опрос для участников встречи.",
  robots: { index: false, follow: false },
};

export default async function PollPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ProjectorPoll key={id} code={id} />;
}
