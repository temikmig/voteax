"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import {
  api,
  ApiError,
  apiErrorMessage,
  jsonHeaders,
  read,
} from "@/shared/api/client";
import { saveDraft } from "@/entities/poll";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";
import { HostPollView } from "./host-poll-view";
import { UnavailablePoll } from "./unavailable-poll";
import { publicResultKey, usePublicResults } from "./public-results";
import styles from "./live-poll.module.css";

function takeHostKey() {
  const page = window as Window & {
    __voteaxHostKey?: { pathname: string; key: string };
  };
  if (page.__voteaxHostKey?.pathname === location.pathname) {
    const key = page.__voteaxHostKey.key;
    delete page.__voteaxHostKey;
    return key;
  }
  const params = new URLSearchParams(location.hash.slice(1));
  if (!params.has("key")) return null;
  history.replaceState(history.state, "", location.pathname + location.search);
  return params.get("key");
}

export function HostPoll({ code }: { code: string }) {
  const client = useQueryClient();
  const router = useRouter();
  const key = useRef<string | null>(null);
  const consumed = useRef(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const hostKey = ["host", code] as const;
  const resultsKey = publicResultKey(code);
  const path = { code };
  const host = useQuery({
    queryKey: hostKey,
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    refetchOnMount: "always",
    queryFn: async ({ signal }) => {
      if (!consumed.current) {
        key.current = takeHostKey();
        consumed.current = true;
      }
      if (key.current) {
        read(
          await api.POST("/api/v1/polls/{code}/host/access", {
            params: { path, header: jsonHeaders },
            body: { key: key.current },
            signal,
          }),
        );
        key.current = null;
      }
      return read(
        await api.GET("/api/v1/polls/{code}/host", {
          params: { path },
          signal,
        }),
      );
    },
  });
  const results = usePublicResults(code, host.isSuccess);

  const mutation = useMutation({
    mutationFn: async (command: "open" | "close") => {
      await client.cancelQueries({ queryKey: resultsKey });
      const params = { path, header: jsonHeaders };
      if (command === "open") {
        const opened = read(
          await api.POST("/api/v1/polls/{code}/host/open", {
            params,
            body: {},
          }),
        );
        client.setQueryData(hostKey, (old: typeof host.data) =>
          old ? { ...old, ...opened } : old,
        );
        await client.invalidateQueries({ queryKey: resultsKey });
      } else {
        const closed = read(
          await api.POST("/api/v1/polls/{code}/host/close", {
            params,
            body: {},
          }),
        );
        await client.cancelQueries({ queryKey: resultsKey });
        client.setQueryData(resultsKey, closed);
      }
    },
    onMutate: () => {
      setNotice("");
      setActionError("");
    },
    onError: (error) => {
      setActionError(apiErrorMessage(error));
    },
  });

  if (host.isError) {
    const status = host.error instanceof ApiError ? host.error.status : null;
    if (status === 404) return <UnavailablePoll mode="host" />;
    return (
      <main className={styles.host}>
        <div className="theme-header">
          <Link className="wordmark" href="/">
            <BrandMark />
          </Link>
          <ThemePicker />
        </div>
        <h1>Управление опросом</h1>
        <p role="alert">
          {status === 403
            ? "Откройте сохранённую ссылку ведущего."
            : apiErrorMessage(host.error)}
        </p>
        {status !== 403 && (
          <button className="button" onClick={() => void host.refetch()}>
            Попробовать ещё раз
          </button>
        )}
        <Link className="quiet-button" href={`/screen/${code}`}>
          Публичные результаты
        </Link>
      </main>
    );
  }
  if (!host.data)
    return (
      <main className={styles.host}>
        <p role="status">Загружаем опрос…</p>
      </main>
    );
  if (results.error instanceof ApiError && results.error.status === 404) {
    return <UnavailablePoll mode="host" />;
  }

  const details = host.data;
  const publicUrl = new URL(`/v/${code}`, location.origin).href;
  const summary = results.data;
  const state =
    summary?.state === "closed"
      ? "closed"
      : details.state === "open"
        ? "open"
        : (summary?.state ?? details.state);

  async function copy(url: string, success: string) {
    try {
      await navigator.clipboard.writeText(url);
      setNotice(success);
      setActionError("");
    } catch {
      setNotice("");
      setActionError(
        "Не удалось скопировать ссылку. Проверьте доступ к буферу обмена.",
      );
    }
  }

  return (
    <HostPollView
      poll={{
        question: details.question,
        state,
        options: details.options,
        results:
          summary?.options ??
          details.options.map((option) => ({ ...option, count: 0 })),
      }}
      publicUrl={publicUrl}
      expiresAt={details.expires_at}
      screenHref={`/screen/${code}`}
      busy={mutation.isPending}
      connection={results.lastUpdated ? "offline" : "online"}
      lastUpdated={results.lastUpdated}
      error={actionError}
      notice={notice}
      onOpen={() => mutation.mutate("open")}
      onClose={() => mutation.mutate("close")}
      onCopyPublicUrl={() =>
        void copy(publicUrl, "Ссылка для зала скопирована.")
      }
      onSaveAccess={() => {
        const url = new URL(details.host_url, location.origin);
        if (
          url.origin === location.origin &&
          url.pathname === `/host/${code}`
        ) {
          void copy(url.href, "Приватная ссылка ведущего скопирована.");
        }
      }}
      onDuplicate={() => {
        const saved = saveDraft({
          question: details.question,
          options: details.options.map(({ label }) => label),
        });
        if (!saved) {
          setActionError(
            "Не удалось сохранить черновик. Проверьте настройки браузера.",
          );
          return;
        }
        router.push("/");
      }}
    />
  );
}
