export type PollDraft = {
  question: string;
  options: { label: string }[];
};

export type CreateInput = {
  question: string;
  options: string[];
};

export function normalizeText(value: string) {
  return value.trim().replace(/\s+/gu, " ").normalize("NFC");
}

function length(value: string) {
  return [...normalizeText(value)].length;
}

function validText(value: string) {
  return !value.includes(String.fromCharCode(0));
}

export function questionError(value: string) {
  const size = length(value);
  return (
    (size >= 1 && size <= 120 && validText(value)) ||
    "Введите вопрос длиной от 1 до 120 символов без недопустимых знаков."
  );
}

export function optionError(value: string, index: number, draft: PollDraft) {
  const size = length(value);
  if (size < 1 || size > 48 || !validText(value)) {
    return "Введите вариант длиной от 1 до 48 символов без недопустимых знаков.";
  }
  const normalized = normalizeText(value).toLocaleLowerCase("ru");
  if (
    draft.options.some(
      (option, other) =>
        other !== index &&
        normalized === normalizeText(option.label).toLocaleLowerCase("ru"),
    )
  ) {
    return "Этот вариант уже есть.";
  }
  return true;
}

export function normalizeDraft(value: PollDraft): CreateInput {
  return {
    question: normalizeText(value.question),
    options: value.options.map(({ label }) => normalizeText(label)),
  };
}
