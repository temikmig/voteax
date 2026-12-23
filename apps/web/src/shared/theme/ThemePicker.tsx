"use client";

import { useSyncExternalStore } from "react";

import { THEME_STORAGE_KEY } from "./theme-preference";

type Theme = "system" | "light" | "dark";

const changeEvent = "voteax-theme-change";

function subscribe(update: () => void) {
  function syncTheme(event: StorageEvent) {
    if (event.key === THEME_STORAGE_KEY) {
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

export function ThemePicker() {
  const theme = useSyncExternalStore(
    subscribe,
    getTheme,
    () => "system" as Theme,
  );

  return (
    <label className="theme-picker">
      Тема
      <select
        value={theme}
        onChange={(event) => setTheme(event.currentTarget.value as Theme)}
      >
        <option value="system">Системная</option>
        <option value="light">Светлая</option>
        <option value="dark">Тёмная</option>
      </select>
    </label>
  );
}
