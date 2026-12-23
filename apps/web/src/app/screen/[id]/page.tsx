import type { Metadata } from "next";
import { ProjectorPoll } from "@/features/live-poll";
import { APP_TITLE } from "@/shared/app-title";

export const metadata: Metadata = {
  title: APP_TITLE,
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
