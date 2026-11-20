import type { components } from "@/shared/api/schema";

export type PollState = components["schemas"]["PollState"];
export type Option = Pick<components["schemas"]["OptionBody"], "id" | "label">;
export type ResultOption = Option & { count: number };

const numberFormat = new Intl.NumberFormat("ru");
const ratioFormat = new Intl.NumberFormat("ru", { style: "percent" });
const votePlural = new Intl.PluralRules("ru");

export function formatCount(count: number) {
  return numberFormat.format(count);
}

export function formatShare(percent: number) {
  return ratioFormat.format(percent / 100);
}

export function formatVoteCount(count: number) {
  const category = votePlural.select(count);
  const noun =
    category === "one" ? "голос" : category === "few" ? "голоса" : "голосов";
  return `${formatCount(count)} ${noun}`;
}

export function summarizeResults(options: readonly ResultOption[]) {
  const total = options.reduce((sum, option) => sum + option.count, 0);
  const maximum = options.reduce(
    (highest, option) => Math.max(highest, option.count),
    0,
  );
  const shares = options.map((option, index) => {
    const scaled = option.count * 100;
    return {
      index,
      percent: total > 0 ? Math.floor(scaled / total) : 0,
      remainder: total > 0 ? scaled % total : 0,
    };
  });

  if (total > 0) {
    const remaining =
      100 - shares.reduce((sum, share) => sum + share.percent, 0);
    const ranked = [...shares].sort(
      (left, right) =>
        right.remainder - left.remainder || left.index - right.index,
    );
    for (const share of ranked.slice(0, remaining)) share.percent += 1;
  }

  return {
    total,
    percentages: shares.map((share) => share.percent),
    leaders: options.filter(
      (option) => maximum > 0 && option.count === maximum,
    ),
  };
}
