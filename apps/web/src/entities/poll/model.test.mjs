import assert from "node:assert/strict";
import test from "node:test";

import { formatVoteCount, summarizeResults } from "./model.ts";

test("the largest remainders preserve order and sum to 100", () => {
  const options = [1, 1, 1].map((count, index) => ({
    id: String(index),
    label: `Вариант ${index}`,
    count,
  }));

  const { leaders, percentages, total } = summarizeResults(options);

  assert.equal(total, 3);
  assert.deepEqual(percentages, [34, 33, 33]);
  assert.deepEqual(leaders, options);
});

test("zero counts produce neither percentages nor leaders", () => {
  const options = [{ id: "1", label: "Вариант", count: 0 }];

  assert.deepEqual(summarizeResults(options), {
    total: 0,
    percentages: [0],
    leaders: [],
  });
});

test("Russian tally follows plural rules", () => {
  assert.equal(formatVoteCount(1), "1 голос");
  assert.equal(formatVoteCount(3), "3 голоса");
  assert.equal(formatVoteCount(11), "11 голосов");
});
