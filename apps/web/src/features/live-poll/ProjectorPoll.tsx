"use client";

import { ApiError } from "@/shared/api/client";
import { ProjectorPollView } from "./projector-poll-view";
import {
  PublicPollNotice,
  publicVoteUrl,
  usePublicResults,
} from "./public-results";
import { UnavailablePoll } from "./unavailable-poll";

export function ProjectorPoll({ code }: { code: string }) {
  const results = usePublicResults(code);
  if (results.error instanceof ApiError && results.error.status === 404) {
    return <UnavailablePoll mode="projector" />;
  }
  const poll = results.data;
  if (!poll)
    return (
      <PublicPollNotice
        error={results.error}
        retry={() => void results.refetch()}
        projector
      />
    );
  return (
    <ProjectorPollView
      poll={{ ...poll, results: poll.options }}
      publicUrl={publicVoteUrl(code)}
      connection={results.lastUpdated ? "offline" : "online"}
      lastUpdated={results.lastUpdated}
    />
  );
}
