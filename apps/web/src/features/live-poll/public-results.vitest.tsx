import {
  QueryClient,
  QueryClientProvider,
  focusManager,
} from "@tanstack/react-query";
import { act, cleanup, renderHook } from "@testing-library/react";
import type { PropsWithChildren } from "react";
import { afterEach, expect, test, vi } from "vitest";

import { api } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";

import { usePublicResults } from "./public-results";

type Snapshot = components["schemas"]["ResultsBody"];

function snapshot(a: number, b: number): Snapshot {
  return {
    state: "open",
    question: "Готовы?",
    total: a + b,
    options: [
      { id: "a", label: "Да", count: a },
      { id: "b", label: "Нет", count: b },
    ],
  };
}

function observeResults() {
  const client = new QueryClient();
  return renderHook(() => usePublicResults("TESTPOLL"), {
    wrapper: ({ children }: PropsWithChildren) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    ),
  });
}

async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

afterEach(() => {
  cleanup();
  focusManager.setFocused(undefined);
  vi.restoreAllMocks();
  vi.useRealTimers();
});

test("hidden tabs pause polling and refresh immediately on return", async () => {
  vi.useFakeTimers();
  vi.spyOn(Math, "random").mockReturnValue(0);
  const request = vi.spyOn(api, "GET").mockResolvedValue({
    data: snapshot(1, 0),
    response: new Response(),
  });
  const { result } = observeResults();
  await advance(10);
  expect(result.current.data?.total).toBe(1);

  act(() => focusManager.setFocused(false));
  await advance(8_000);
  expect(request).toHaveBeenCalledTimes(1);

  act(() => focusManager.setFocused(true));
  await advance(10);
  expect(request).toHaveBeenCalledTimes(2);
});

test("a stale response and a lost connection preserve the last result until retry succeeds", async () => {
  vi.useFakeTimers();
  vi.spyOn(Math, "random").mockReturnValue(0);
  const request = vi
    .spyOn(api, "GET")
    .mockResolvedValueOnce({ data: snapshot(2, 1), response: new Response() })
    .mockResolvedValueOnce({ data: snapshot(1, 4), response: new Response() })
    .mockRejectedValueOnce(new TypeError("Network unavailable"))
    .mockResolvedValueOnce({ data: snapshot(3, 2), response: new Response() });
  const { result } = observeResults();
  await advance(10);
  expect(result.current.data?.options[0].count).toBe(2);

  act(() => result.current.refetch());
  await advance(10);
  expect(result.current.error?.message).toContain("устаревшие");
  expect(result.current.data?.options[0].count).toBe(2);

  act(() => result.current.refetch());
  await advance(10);
  expect(result.current.isError).toBe(true);
  expect(result.current.data?.total).toBe(3);

  act(() => result.current.refetch());
  await advance(10);
  expect(request).toHaveBeenCalledTimes(4);
  expect(result.current.isError).toBe(false);
  expect(result.current.data?.total).toBe(5);
});
