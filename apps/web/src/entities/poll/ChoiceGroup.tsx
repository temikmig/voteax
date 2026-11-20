"use client";

import { useId } from "react";
import type { Option } from "./model";
import styles from "./poll.module.css";

export function ChoiceGroup({
  options,
  value,
  onChange,
  name,
  disabled = false,
}: {
  options: readonly Option[];
  value: string | null;
  onChange: (id: string) => void;
  name?: string;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <fieldset className={styles.choices} disabled={disabled}>
      <legend className={styles["sr-only"]}>Варианты ответа</legend>
      {options.map((option) => (
        <label className={styles.choice} key={option.id}>
          <input
            type="radio"
            name={name ?? id}
            value={option.id}
            checked={value === option.id}
            onChange={() => onChange(option.id)}
          />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}
