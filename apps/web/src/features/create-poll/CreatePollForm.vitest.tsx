import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { CreatePollForm } from "./CreatePollForm";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
afterEach(cleanup);

test("invalid submission focuses the first error and a corrected draft can be submitted", async () => {
  const user = userEvent.setup();
  const onCreate = vi.fn();
  render(<CreatePollForm onCreate={onCreate} />);
  const submit = screen.getByRole("button", { name: "Создать опрос" });
  const question = screen.getByRole("textbox", { name: "Вопрос" });
  await user.click(submit);
  await waitFor(() => {
    expect(document.activeElement).toBe(question);
    expect(question.getAttribute("aria-invalid")).toBe("true");
  });
  expect(onCreate).not.toHaveBeenCalled();

  await user.type(question, "  Готовы начать?  ");
  await user.type(screen.getByRole("textbox", { name: "Вариант 1" }), " Да ");
  await user.type(screen.getByRole("textbox", { name: "Вариант 2" }), " Нет ");
  await user.click(submit);
  await waitFor(() =>
    expect(onCreate).toHaveBeenCalledWith({
      question: "Готовы начать?",
      options: ["Да", "Нет"],
    }),
  );
});
