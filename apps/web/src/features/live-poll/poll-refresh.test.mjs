import assert from "node:assert/strict";
import { test } from "node:test";

import {
  advancesSnapshot,
  publicResultsCredentials,
  refreshDelay,
} from "./poll-refresh.ts";

test("protected Preview includes only same-origin credentials", () => {
  assert.equal(publicResultsCredentials("preview"), "same-origin");
  assert.equal(publicResultsCredentials("production"), "omit");
  assert.equal(publicResultsCredentials(undefined), "omit");
});

function snapshot(state, a, b) {
  return {
    state,
    question: "Вопрос",
    total: a + b,
    options: [
      { id: "a", label: "А", count: a },
      { id: "b", label: "Б", count: b },
    ],
  };
}

test("a snapshot cannot decrease a single option or regress the poll state", () => {
  const previous = snapshot("open", 2, 1);
  assert.equal(advancesSnapshot(previous, snapshot("open", 1, 4)), false);
  assert.equal(advancesSnapshot(previous, snapshot("draft", 2, 2)), false);
  assert.equal(advancesSnapshot(previous, snapshot("closed", 2, 2)), true);
  assert.equal(advancesSnapshot(snapshot("closed", 2, 2), previous), false);
});

test("jittered polling backs off and caps normal retries at 15 seconds", () => {
  assert.equal(refreshDelay(0, 0), 2000);
  assert.equal(refreshDelay(0, 0.8), 2200);
  assert.equal(refreshDelay(1, 0.8), 4400);
  assert.equal(refreshDelay(2, 0.8), 8400);
  assert.equal(refreshDelay(20, 0.8), 14901);
  assert.ok(refreshDelay(20, 0.99) <= 15000);
});
