import Link from "next/link";
import { QuestionBlock } from "@/entities/poll";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";
import styles from "./live-poll.module.css";

const title = {
  host: "Управление опросом",
  audience: "Голосование",
  projector: "Опрос на экране",
};

export function UnavailablePoll({ mode }: { mode: keyof typeof title }) {
  const projector = mode === "projector";
  return (
    <main className={projector ? styles.projector : styles.audience}>
      <div className="theme-header">
        <Link className="wordmark" href="/">
          <BrandMark />
        </Link>
        {!projector && <ThemePicker />}
      </div>
      <header className={projector ? styles["projector-header"] : styles.intro}>
        <QuestionBlock question={title[mode]} />
        <p>Опрос пока недоступен. Проверьте ссылку или создайте новый опрос.</p>
      </header>
      <Link className="button" href="/">
        Создать опрос
      </Link>
    </main>
  );
}
