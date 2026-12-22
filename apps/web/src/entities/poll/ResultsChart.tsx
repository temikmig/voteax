import {
  formatCount,
  formatShare,
  formatVoteCount,
  summarizeResults,
} from "./model";
import type { ResultOption } from "./model";
import styles from "./poll.module.css";

export function ResultRow({
  option,
  percent,
  selected,
}: {
  option: ResultOption;
  percent: number;
  selected: boolean;
}) {
  return (
    <li className={styles["result-row"]} data-selected={selected}>
      <span className={styles["result-label"]}>
        {option.label}
        {selected ? <span className={styles.selected}>Ваш выбор</span> : null}
      </span>
      <span className={styles.count}>{formatCount(option.count)}</span>
      <span className={styles.percent}>{formatShare(percent)}</span>
      <span className={styles.track} aria-hidden="true">
        <span className={styles.bar} style={{ inlineSize: `${percent}%` }} />
      </span>
    </li>
  );
}

export function ResultsChart({
  options,
  selectedId = null,
  final = false,
  showTotal = true,
}: {
  options: readonly ResultOption[];
  selectedId?: string | null;
  final?: boolean;
  showTotal?: boolean;
}) {
  const { leaders, percentages, total } = summarizeResults(options);
  return (
    <section className={styles.results} aria-label="Результаты голосования">
      <ul className={styles["result-list"]}>
        {options.map((option, index) => (
          <ResultRow
            key={option.id}
            option={option}
            percent={percentages[index]}
            selected={selectedId === option.id}
          />
        ))}
      </ul>
      {showTotal || (final && (total === 0 || leaders.length > 1)) ? (
        <div className={styles["result-summary"]}>
          {final && total === 0 ? (
            <p>Никто не проголосовал</p>
          ) : showTotal ? (
            <p>{formatVoteCount(total)}</p>
          ) : null}
          {final && leaders.length > 1 ? <p>Ничья</p> : null}
        </div>
      ) : null}
    </section>
  );
}
