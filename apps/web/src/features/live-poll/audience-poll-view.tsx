"use client";

import Link from "next/link";

import type { FormEvent } from "react";
import {
  ChoiceGroup,
  PollStatus,
  QuestionBlock,
  ResultsChart,
} from "@/entities/poll";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";
import type { Connection, PollResultsViewData } from "./view-data";
import styles from "./live-poll.module.css";

interface AudiencePollProps {
  poll: PollResultsViewData;
  selection: string | null;
  acceptedId?: string | null;
  connection?: Connection;
  lastUpdated?: string;
  busy?: boolean;
  recovery?: "checking" | "retry";
  error?: string;
  onSelect: (optionId: string) => void;
  onSubmit: () => void;
}

export function AudiencePollView({
  poll,
  selection,
  acceptedId,
  connection = "online",
  lastUpdated,
  busy = false,
  recovery,
  error,
  onSelect,
  onSubmit,
}: AudiencePollProps) {
  const accepted = poll.options.find((option) => option.id === acceptedId);
  const canVote = poll.state === "open" && !acceptedId;
  const showResults = poll.state === "closed" || Boolean(acceptedId);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selection && canVote && !busy) onSubmit();
  }

  return (
    <main className={styles.audience}>
      <div className="theme-header">
        <Link className="wordmark" href="/">
          <BrandMark />
        </Link>
        <ThemePicker />
      </div>
      <header className={styles.intro}>
        <PollStatus
          state={poll.state}
          connection={connection}
          lastUpdated={lastUpdated}
        />
        <QuestionBlock question={poll.question} />
      </header>

      {accepted && (
        <p className={styles.receipt} role="status">
          Ваш голос за «{accepted.label}» учтён.
        </p>
      )}

      {recovery === "checking" && (
        <p role="status">Проверяем, дошёл ли голос…</p>
      )}
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      {canVote && (
        <form
          className={styles["vote-form"]}
          onSubmit={submit}
          aria-busy={busy}
        >
          <ChoiceGroup
            name="audience-choice"
            options={poll.options}
            value={selection}
            onChange={onSelect}
            disabled={busy || Boolean(recovery)}
          />
          <div className={styles["vote-actions"]}>
            <button
              type="submit"
              className="button"
              disabled={!selection || busy}
            >
              {recovery === "retry"
                ? "Повторить отправку"
                : busy
                  ? "Отправляем…"
                  : "Проголосовать"}
            </button>
          </div>
        </form>
      )}

      {showResults && (
        <section
          className={styles["audience-results"]}
          aria-label="Результаты опроса"
        >
          <ResultsChart
            options={poll.results}
            selectedId={acceptedId}
            final={poll.state === "closed"}
          />
        </section>
      )}
    </main>
  );
}
