"use client";

import Link from "next/link";

import { useRef } from "react";
import {
  formatVoteCount,
  JoinPanel,
  PollStatus,
  QuestionBlock,
  ResultsChart,
} from "@/entities/poll";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";
import {
  totalVotes,
  type Connection,
  type PollResultsViewData,
} from "./view-data";
import styles from "./live-poll.module.css";

const expiresFormat = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "long",
  timeStyle: "short",
  timeZone: "UTC",
});

interface HostPollProps {
  poll: PollResultsViewData;
  publicUrl: string;
  screenHref: string;
  expiresAt: string;
  connection?: Connection;
  lastUpdated?: string;
  busy?: boolean;
  error?: string;
  notice?: string;
  onCopyPublicUrl: () => void;
  onSaveAccess: () => void;
  onOpen: () => void;
  onClose: () => void;
  onDuplicate: () => void;
}

export function HostPollView({
  poll,
  publicUrl,
  screenHref,
  expiresAt,
  connection = "online",
  lastUpdated,
  busy = false,
  error,
  notice,
  onCopyPublicUrl,
  onSaveAccess,
  onOpen,
  onClose,
  onDuplicate,
}: HostPollProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closed = poll.state === "closed";

  function confirmClose() {
    dialog.current?.close();
    if (!busy && poll.state === "open") onClose();
  }

  return (
    <main className={styles.host}>
      <div className={styles["host-top"]}>
        <div className="theme-header">
          <Link className="wordmark" href="/">
            <BrandMark />
          </Link>
          <ThemePicker />
        </div>
        <Link
          className="quiet-button"
          href={screenHref}
          target="_blank"
          rel="noopener noreferrer"
        >
          Открыть проектор
        </Link>
      </div>
      <header className={styles.intro}>
        <p className="eyebrow">Управление опросом</p>
        <QuestionBlock question={poll.question} />
        <div className={styles["host-status"]}>
          <PollStatus
            state={poll.state}
            connection={connection}
            lastUpdated={lastUpdated}
          />
          <p>
            Доступ до{" "}
            <time dateTime={expiresAt}>
              {expiresFormat.format(new Date(expiresAt))} UTC
            </time>
          </p>
        </div>
      </header>

      <div className={styles["host-actions"]} aria-busy={busy}>
        {poll.state === "draft" && (
          <button
            type="button"
            className="button"
            onClick={onOpen}
            disabled={busy}
          >
            Начать голосование
          </button>
        )}
        {poll.state === "open" && (
          <button
            type="button"
            className="button"
            disabled={busy}
            onClick={() => dialog.current?.showModal()}
          >
            Завершить голосование
          </button>
        )}
        <button type="button" className="quiet-button" onClick={onSaveAccess}>
          Сохранить доступ ведущего
        </button>
        {poll.state !== "open" && (
          <button type="button" className="quiet-button" onClick={onDuplicate}>
            Скопировать в новый опрос
          </button>
        )}
      </div>
      {notice && <p role="status">{notice}</p>}
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <div
        className={
          closed ? styles["host-results-only"] : styles["host-results"]
        }
      >
        <section aria-labelledby="host-results-heading">
          <div className={styles["result-heading"]}>
            <h2 id="host-results-heading">{closed ? "Итоги" : "Результаты"}</h2>
            <span className={styles.total}>
              {formatVoteCount(totalVotes(poll.results))}
            </span>
          </div>
          <ResultsChart
            options={poll.results}
            final={closed}
            showTotal={false}
          />
        </section>
        {!closed && (
          <aside
            className={styles["host-join"]}
            aria-label="Присоединение к опросу"
          >
            <JoinPanel url={publicUrl}>
              <button
                type="button"
                className="quiet-button"
                onClick={onCopyPublicUrl}
              >
                Скопировать ссылку для зала
              </button>
            </JoinPanel>
          </aside>
        )}
      </div>

      <dialog
        ref={dialog}
        className={styles.dialog}
        aria-labelledby="confirm-close-heading"
      >
        <h2 id="confirm-close-heading">Завершить голосование?</h2>
        <p>Новые голоса больше не будут приниматься.</p>
        <div className={styles["host-actions"]}>
          <form method="dialog">
            <button type="submit" className="quiet-button">
              Отмена
            </button>
          </form>
          <button type="button" className="button" onClick={confirmClose}>
            Завершить
          </button>
        </div>
      </dialog>
    </main>
  );
}
