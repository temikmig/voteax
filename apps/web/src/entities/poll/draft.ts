type Draft = { question: string; options: string[] };

const draftKey = "voteax:new-poll-draft";

export function saveDraft(draft: Draft): boolean {
  try {
    sessionStorage.setItem(draftKey, JSON.stringify(draft));
    return true;
  } catch {
    return false;
  }
}

export function loadDraft(): Draft | undefined {
  try {
    const value = JSON.parse(
      sessionStorage.getItem(draftKey) ?? "null",
    ) as Partial<Draft> | null;
    if (
      typeof value?.question === "string" &&
      Array.isArray(value.options) &&
      value.options.length >= 2 &&
      value.options.length <= 6 &&
      value.options.every((option) => typeof option === "string")
    ) {
      return { question: value.question, options: value.options };
    }
  } catch {
    // The form still works when storage is disabled.
  }
}

export function clearDraft() {
  try {
    sessionStorage.removeItem(draftKey);
  } catch {
    // The form still works when storage is disabled.
  }
}
