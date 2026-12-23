import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";

import { ChoiceGroup } from "./ChoiceGroup";
import { ResultsChart } from "./ResultsChart";

const longLabel = "Очень длинный вариант ответа ".repeat(4).trim();
const choices = [
  { id: "a", label: longLabel },
  { id: "b", label: "Второй" },
  { id: "c", label: "Третий" },
];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function ControlledChoices() {
  const [selection, setSelection] = useState<string | null>(null);
  return (
    <ChoiceGroup
      options={choices}
      value={selection}
      name="test-poll"
      onChange={setSelection}
    />
  );
}

test("keyboard users can select and change a choice with its full label", async () => {
  const user = userEvent.setup();
  render(<ControlledChoices />);
  const first = screen.getByRole<HTMLInputElement>("radio", {
    name: longLabel,
  });
  const second = screen.getByRole<HTMLInputElement>("radio", {
    name: "Второй",
  });

  await user.tab();
  expect(document.activeElement).toBe(first);
  await user.keyboard(" ");
  expect(first.checked).toBe(true);
  // jsdom omits CSS.escape, and the fixture radio name uses only safe characters.
  vi.stubGlobal("CSS", { escape: (name: string) => name });
  await user.keyboard("{ArrowDown}");
  expect(document.activeElement).toBe(second);
  expect(second.checked).toBe(true);
  expect(first.checked).toBe(false);
});

test("final results render zero votes and ties, with 1/1/1 rounding to 100 percent", () => {
  const { rerender } = render(
    <ResultsChart
      options={choices.map((choice) => ({ ...choice, count: 0 }))}
      final
    />,
  );
  expect(screen.getByText("Никто не проголосовал")).toBeTruthy();
  expect(screen.getAllByText(/0\s*%/)).toHaveLength(3);

  rerender(
    <ResultsChart
      options={choices.map((choice) => ({ ...choice, count: 1 }))}
      final
    />,
  );
  expect(screen.getByText("Ничья")).toBeTruthy();
  const percentages = screen
    .getAllByRole("listitem")
    .map((row) =>
      Number.parseInt(within(row).getByText(/%/).textContent ?? "", 10),
    );
  expect(percentages).toEqual([34, 33, 33]);
  expect(
    within(screen.getAllByRole("listitem")[0]).getByText(longLabel),
  ).toBeTruthy();
});
