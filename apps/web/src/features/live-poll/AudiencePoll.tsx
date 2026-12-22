"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import {
  api,
  ApiError,
  apiErrorMessage,
  ensureSession,
  jsonHeaders,
  read,
} from "@/shared/api/client";
import { AudiencePollView } from "./audience-poll-view";
import {
  PublicPollNotice,
  publicResultKey,
  usePublicResults,
} from "./public-results";
import { UnavailablePoll } from "./unavailable-poll";

export function AudiencePoll({ code }: { code: string }) {
  const cache = useQueryClient();
  const results = usePublicResults(code);
  const receiptKey = ["poll-receipt", code] as const;
  const [selection, select] = useState<string | null>(null);
  const submitting = useRef(false);

  async function getReceipt(signal?: AbortSignal) {
    return read(
      await api.GET("/api/v1/polls/{code}/me", {
        params: { path: { code } },
        signal,
      }),
    );
  }

  const receipt = useQuery({
    queryKey: receiptKey,
    queryFn: ({ signal }) => getReceipt(signal),
    enabled: Boolean(results.data),
    retry: false,
  });

  const vote = useMutation({
    mutationFn: async (optionId: string) => {
      await ensureSession();
      try {
        return read(
          await api.POST("/api/v1/polls/{code}/votes", {
            params: { path: { code }, header: jsonHeaders },
            body: { option_id: optionId },
          }),
        );
      } catch (error) {
        try {
          const saved = await getReceipt();
          if (saved) return saved;
        } catch {
          // Keep the original error and the selected option available for retry.
        }
        throw error;
      }
    },
    onSuccess: async (saved) => {
      await cache.cancelQueries({ queryKey: receiptKey });
      cache.setQueryData(receiptKey, saved);
    },
    onSettled: async () => {
      try {
        await cache.invalidateQueries({ queryKey: publicResultKey(code) });
      } finally {
        submitting.current = false;
      }
    },
  });

  const poll = results.data;
  if (results.error instanceof ApiError && results.error.status === 404) {
    return <UnavailablePoll mode="audience" />;
  }
  if (!poll)
    return (
      <PublicPollNotice
        error={results.error}
        retry={() => void results.refetch()}
      />
    );
  if (receipt.error && poll.state !== "closed")
    return (
      <PublicPollNotice
        error={receipt.error}
        retry={() => void receipt.refetch()}
      />
    );

  return (
    <AudiencePollView
      poll={{ ...poll, results: poll.options }}
      selection={selection}
      acceptedId={receipt.data?.option_id}
      connection={results.isError ? "offline" : "online"}
      busy={receipt.isPending || vote.isPending}
      error={vote.error ? apiErrorMessage(vote.error) : undefined}
      onSelect={select}
      onSubmit={() => {
        if (
          selection &&
          !submitting.current &&
          receipt.isSuccess &&
          !receipt.data
        ) {
          submitting.current = true;
          vote.mutate(selection);
        }
      }}
    />
  );
}
