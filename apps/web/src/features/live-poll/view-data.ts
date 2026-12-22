import type { Option, PollState, ResultOption } from "@/entities/poll";

export interface PollViewData {
  question: string;
  state: PollState;
  options: Option[];
}

export interface PollResultsViewData extends PollViewData {
  results: ResultOption[];
}

export type Connection = "online" | "offline";

export function totalVotes(options: ResultOption[]) {
  return options.reduce((total, item) => total + item.count, 0);
}
