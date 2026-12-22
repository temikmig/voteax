import styles from "./poll.module.css";

export function QuestionBlock({
  question,
  level = 1,
}: {
  question: string;
  level?: 1 | 2 | 3;
}) {
  const Heading = `h${level}` as const;
  return <Heading className={styles.question}>{question}</Heading>;
}
