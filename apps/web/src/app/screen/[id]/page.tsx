import type { Metadata } from "next";
import { UnavailablePoll } from "@/features/live-poll";

export const metadata: Metadata = {
  title: "Опрос — Из зала",
  description: "Опрос для участников встречи.",
  robots: { index: false, follow: false },
};

export default function PollPage() {
  return <UnavailablePoll mode="projector" />;
}
