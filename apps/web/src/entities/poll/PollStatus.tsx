import type { PollState } from "./model";
import styles from "./poll.module.css";

export const pollStatusText: Record<PollState, string> = {
  draft: "Ждём начала",
  open: "Голосование открыто",
  closed: "Голосование завершено",
};

export function PollStatus({
  state,
  connection = "online",
}: {
  state: PollState;
  connection?: "offline" | "online";
}) {
  return (
    <p className={styles.status} data-state={state} role="status">
      <span className={styles["status-marker"]} aria-hidden="true" />
      {pollStatusText[state]}
      {connection === "offline" ? <span> · Связь прервалась</span> : null}
    </p>
  );
}
