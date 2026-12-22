"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api, ApiError, read, apiErrorMessage } from "@/shared/api/client";
import styles from "./live-poll.module.css";

export const publicResultKey = (code: string) =>
  ["poll-results", code] as const;

export function usePublicResults(code: string) {
  return useQuery({
    queryKey: publicResultKey(code),
    queryFn: async ({ signal }) =>
      read(
        await api.GET("/api/v1/polls/{code}/results", {
          params: { path: { code } },
          signal,
          credentials: "omit",
        }),
      ),
    refetchInterval: (query) =>
      query.state.data?.state === "closed" ||
      (query.state.error instanceof ApiError &&
        query.state.error.status === 404)
        ? false
        : 2000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: (query) => query.state.data?.state !== "closed",
    refetchOnReconnect: (query) => query.state.data?.state !== "closed",
    retry: false,
  });
}

export function publicVoteUrl(code: string) {
  if (typeof window === "undefined") return "";
  return new URL(`/v/${encodeURIComponent(code)}`, window.location.origin).href;
}

export function PublicPollNotice({
  error,
  retry,
  projector = false,
}: {
  error?: unknown;
  retry: () => void;
  projector?: boolean;
}) {
  return (
    <main className={projector ? styles.projector : styles.audience}>
      <Link className="wordmark" href="/">
        Из зала
      </Link>
      <h1>Голосование</h1>
      {error ? (
        <>
          <p role="alert">{apiErrorMessage(error)}</p>
          <button type="button" className="quiet-button" onClick={retry}>
            Повторить
          </button>
        </>
      ) : (
        <p role="status">Загружаем опрос…</p>
      )}
    </main>
  );
}
