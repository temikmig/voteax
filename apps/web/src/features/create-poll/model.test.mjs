import assert from "node:assert/strict";
import { test } from "node:test";

import { normalizeDraft, optionError, questionError } from "./model.ts";

test("draft normalizes spacing and Unicode before sending", () => {
  assert.deepEqual(
    normalizeDraft({
      question: "  Е\u0308лка?\n",
      options: [{ label: " Да " }, { label: " Не   знаю" }],
    }),
    { question: "Ёлка?", options: ["Да", "Не знаю"] },
  );
});

test("validation counts code points and finds duplicate normalized options", () => {
  const valid = "😀".repeat(120);
  assert.equal(questionError(valid), true);
  assert.equal(typeof questionError(valid + "😀"), "string");
  assert.equal(typeof questionError("\u0000"), "string");
  assert.equal(
    optionError(" Да ", 1, {
      question: "Придёте?",
      options: [{ label: "да" }, { label: "Да" }],
    }),
    "Этот вариант уже есть.",
  );
});
