"use client";

import { useId, useSyncExternalStore } from "react";

import styles from "./ThemePicker.module.css";

import { THEME_STORAGE_KEY } from "./theme-preference";

type Theme = "system" | "light" | "dark";

const changeEvent = "voteax-theme-change";

function subscribe(update: () => void) {
  function syncTheme(event: StorageEvent) {
    if (event.key === THEME_STORAGE_KEY || event.key === null) {
      const value = event.newValue;
      document.documentElement.dataset.theme =
        value === "light" || value === "dark" ? value : "system";
      update();
    }
  }
  window.addEventListener(changeEvent, update);
  window.addEventListener("storage", syncTheme);
  return () => {
    window.removeEventListener(changeEvent, update);
    window.removeEventListener("storage", syncTheme);
  };
}

function getTheme(): Theme {
  const theme = document.documentElement.dataset.theme;
  return theme === "light" || theme === "dark" ? theme : "system";
}

function setTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // The preference still works for the current page with storage disabled.
  }
  window.dispatchEvent(new Event(changeEvent));
}

const choices = [
  { value: "system", label: "Системная" },
  { value: "light", label: "Светлая" },
  { value: "dark", label: "Тёмная" },
] as const;

function ThemeGlyph({ theme }: { theme: Theme }) {
  return (
    <svg
      className={styles.glyph}
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {theme === "light" && (
        <>
          <circle cx="12" cy="12" r="3.5" />
          <path d="M12 2.8v2m0 14.4v2m9.2-9.2h-2m-14.4 0h-2m15.7-6.5-1.4 1.4M6.9 17.1l-1.4 1.4m13 0-1.4-1.4M6.9 6.9 5.5 5.5" />
        </>
      )}
      {theme === "dark" && (
        <>
          <path d="M20 14.2A8.3 8.3 0 0 1 9.8 4 8.3 8.3 0 1 0 20 14.2Z" />
          <path d="M17.5 4v5m-2.5-2.5h5" />
        </>
      )}
      {theme === "system" && (
        <>
          <rect x="3.5" y="5" width="17" height="11" rx="2" />
          <path d="M12 16v3m-3 0h6" />
        </>
      )}
    </svg>
  );
}

export function ThemePicker() {
  const name = useId();
  const theme = useSyncExternalStore(
    subscribe,
    getTheme,
    () => "system" as Theme,
  );

  return (
    <div
      className={styles.picker}
      role="radiogroup"
      aria-label="Тема"
      data-choice={theme}
    >
      {choices.map(({ value, label }) => (
        <label key={value} className={styles.option} title={label}>
          <input
            className={styles.input}
            type="radio"
            name={name}
            value={value}
            aria-label={label}
            checked={theme === value}
            onChange={() => setTheme(value)}
          />
          <ThemeGlyph theme={value} />
        </label>
      ))}
    </div>
  );
}
