import {
  formatVoteCount,
  JoinPanel,
  PollStatus,
  QuestionBlock,
  ResultsChart,
} from "@/entities/poll";
import { BrandMark } from "@/shared/BrandMark";
import {
  totalVotes,
  type Connection,
  type PollResultsViewData,
} from "./view-data";
import styles from "./live-poll.module.css";

interface ProjectorPollProps {
  poll: PollResultsViewData;
  publicUrl: string;
  connection?: Connection;
  lastUpdated?: string;
}

export function ProjectorPollView({
  poll,
  publicUrl,
  connection = "online",
  lastUpdated,
}: ProjectorPollProps) {
  const closed = poll.state === "closed";

  return (
    <main
      className={styles.projector}
      data-density={poll.results.length >= 5 ? "compact" : undefined}
    >
      <header className={styles["projector-header"]}>
        <div className={styles["projector-meta"]}>
          <span className="wordmark">
            <BrandMark />
          </span>
          <PollStatus
            state={poll.state}
            connection={connection}
            lastUpdated={lastUpdated}
          />
        </div>
        <QuestionBlock question={poll.question} />
      </header>
      <div
        className={
          closed
            ? styles["projector-results-only"]
            : styles["projector-results"]
        }
      >
        <section aria-label="Результаты опроса">
          <ResultsChart
            options={poll.results}
            final={closed}
            showTotal={false}
          />
        </section>
        {!closed && (
          <aside
            className={styles["projector-join"]}
            aria-label="Присоединение к опросу"
          >
            <JoinPanel url={publicUrl} />
          </aside>
        )}
      </div>
      <footer className={styles["projector-footer"]}>
        <p>Всего ответов</p>
        <p className={styles.total}>
          {formatVoteCount(totalVotes(poll.results))}
        </p>
      </footer>
    </main>
  );
}
