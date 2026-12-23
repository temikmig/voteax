"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, read, apiErrorMessage } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";
import {
  advancesSnapshot,
  publicResultsCredentials,
  refreshDelay,
} from "./poll-refresh";
import styles from "./live-poll.module.css";

export const publicResultKey = (code: string) =>
  ["poll-results", code] as const;

type Snapshot = components["schemas"]["ResultsBody"];

function terminal(query: { state: { data?: Snapshot; error: Error | null } }) {
  return (
    query.state.data?.state === "closed" ||
    (query.state.error instanceof ApiError && query.state.error.status === 404)
  );
}

const staleAfter = 6000;

function delayInitialRead(signal: AbortSignal) {
  signal.throwIfAborted();
  return new Promise<void>((resolve, reject) => {
    function abort() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    const timer = setTimeout(
      () => {
        signal.removeEventListener("abort", abort);
        resolve();
      },
      Math.floor(Math.random() * 250),
    );
    signal.addEventListener("abort", abort, { once: true });
  });
}

export function usePublicResults(code: string, enabled = true) {
  const client = useQueryClient();
  const key = publicResultKey(code);
  const retry = useRef({
    failures: 0,
    until: 0,
    retryAfterUntil: 0,
    blocked: null as ApiError | null,
  });
  const result = useQuery({
    queryKey: key,
    enabled,
    queryFn: async ({ signal }) => {
      if (retry.current.blocked && Date.now() < retry.current.retryAfterUntil)
        throw retry.current.blocked;
      try {
        if (!client.getQueryData(key) && retry.current.failures === 0)
          await delayInitialRead(signal);
        const next = read(
          await api.GET("/api/v1/polls/{code}/results", {
            params: { path: { code } },
            signal,
            credentials: publicResultsCredentials(
              process.env.NEXT_PUBLIC_VERCEL_ENV,
            ),
          }),
        );
        signal.throwIfAborted();
        const previous = client.getQueryData<Snapshot>(key);
        if (!advancesSnapshot(previous, next)) {
          throw new Error("Сервер вернул устаревшие результаты.");
        }
        retry.current = {
          failures: 0,
          until: 0,
          retryAfterUntil: 0,
          blocked: null,
        };
        return next;
      } catch (error) {
        signal.throwIfAborted();
        retry.current.failures += 1;
        const retryAfter =
          error instanceof ApiError ? error.retryAfter : undefined;
        retry.current.retryAfterUntil =
          retryAfter === undefined ? 0 : Date.now() + retryAfter;
        retry.current.blocked =
          retryAfter !== undefined && error instanceof ApiError ? error : null;
        retry.current.until =
          Date.now() +
          Math.max(refreshDelay(retry.current.failures), retryAfter ?? 0);
        throw error;
      }
    },
    refetchInterval: (query) => {
      if (terminal(query)) return false;
      const wait = retry.current.until - Date.now();
      return wait > 0 ? wait : refreshDelay(retry.current.failures);
    },
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: (query) =>
      !terminal(query) && Date.now() >= retry.current.retryAfterUntil,
    refetchOnReconnect: (query) =>
      !terminal(query) && Date.now() >= retry.current.retryAfterUntil,
    refetchOnMount: (query) =>
      !terminal(query) && Date.now() >= retry.current.retryAfterUntil,
    retry: false,
    retryOnMount: false,
  });
  const [expiredUpdate, setExpiredUpdate] = useState(0);
  const updatedAt = result.dataUpdatedAt;
  const closed = result.data?.state === "closed";
  useEffect(() => {
    if (!updatedAt || closed) return;
    const timer = window.setTimeout(
      () => setExpiredUpdate(updatedAt),
      Math.max(0, updatedAt + staleAfter - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [updatedAt, closed]);
  const lastUpdated =
    updatedAt && !closed && updatedAt === expiredUpdate
      ? new Date(updatedAt).toISOString()
      : undefined;
  function refetch() {
    if (Date.now() >= retry.current.retryAfterUntil)
      void result.refetch({ cancelRefetch: false });
  }
  return { ...result, refetch, lastUpdated };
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
      <div className="theme-header">
        <Link className="wordmark" href="/">
          <BrandMark />
        </Link>
        {!projector && <ThemePicker />}
      </div>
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
