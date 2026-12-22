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
  lastUpdated,
}: {
  state: PollState;
  connection?: "offline" | "online";
  lastUpdated?: string;
}) {
  return (
    <p className={styles.status} data-state={state} role="status">
      <span className={styles["status-marker"]} aria-hidden="true" />
      {pollStatusText[state]}
      {connection === "offline" ? (
        <span>
          {" · Связь прервалась"}
          {lastUpdated && (
            <>
              {". Последнее обновление в "}
              <time dateTime={lastUpdated}>
                {new Date(lastUpdated).toLocaleTimeString("ru-RU")}
              </time>
            </>
          )}
        </span>
      ) : null}
    </p>
  );
}
