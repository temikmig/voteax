"use client";

import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

type FieldIssue = components["schemas"]["FieldIssue"];

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly errors: readonly FieldIssue[] = [],
    public readonly retryAfter?: number,
  ) {
    super(code);
    this.name = "ApiError";
  }
}

export const api = createClient<paths>({
  credentials: "same-origin",
  cache: "no-store",
  redirect: "error",
  fetch: (request) =>
    fetch(request, {
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(8000)]),
    }),
});

export const jsonHeaders = {
  "X-Poll-Client": "voteax-web",
  "Content-Type": "application/json",
} as const;

function parseRetryAfter(value: string | null) {
  if (!value) return undefined;
  if (/^\d+$/.test(value)) {
    const delay = Number(value) * 1000;
    return Number.isFinite(delay) ? delay : undefined;
  }
  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp)
    ? Math.max(0, timestamp - Date.now())
    : undefined;
}

export function read<T>(result: {
  data?: T;
  error?: unknown;
  response: Response;
}): T {
  if (result.response.ok) return result.data as T;
  const problem = result.error as
    | Partial<components["schemas"]["ProblemBody"]>
    | undefined;
  throw new ApiError(
    result.response.status,
    typeof problem?.code === "string" ? problem.code : "http_error",
    Array.isArray(problem?.errors) ? problem.errors : [],
    parseRetryAfter(result.response.headers.get("Retry-After")),
  );
}

let pendingSession: Promise<void> | undefined;

export function ensureSession(): Promise<void> {
  pendingSession ??= api
    .POST("/api/v1/session", { params: { header: jsonHeaders }, body: {} })
    .then((result) => {
      read(result);
    })
    .finally(() => {
      pendingSession = undefined;
    });
  return pendingSession;
}

export function apiErrorMessage(error: unknown) {
  if (!(error instanceof ApiError)) {
    return "Связь с сервером недоступна. Попробуйте ещё раз.";
  }

  switch (error.code) {
    case "validation_error":
      return "Проверьте выделенные поля.";
    case "host_required":
    case "invalid_host_key":
      return "Для управления нужна приватная ссылка ведущего.";
    case "session_required":
      return "Разрешите сайту сохранять cookie и попробуйте ещё раз.";
    case "key_reused":
      return "Не удалось повторить создание с изменёнными данными.";
    case "poll_not_open":
      return "Голосование сейчас недоступно.";
    case "already_voted":
      return "Ваш голос уже принят.";
  }

  if (error.status === 404)
    return "Опрос не найден или срок действия ссылки истёк.";
  if (error.status === 429)
    return "Слишком много попыток. Попробуйте немного позже.";
  if (error.status >= 500)
    return "Сервис временно недоступен. Попробуйте ещё раз.";
  return "Запрос не выполнен. Попробуйте ещё раз.";
}
