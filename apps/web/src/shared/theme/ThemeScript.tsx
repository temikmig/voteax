import { THEME_STORAGE_KEY } from "./theme-preference";

export function ThemeScript() {
  const source = `(() => {
    const apply = () => {
      try {
        const theme = localStorage.getItem(${JSON.stringify(THEME_STORAGE_KEY)});
        document.documentElement.dataset.theme =
          theme === "light" || theme === "dark" ? theme : "system";
      } catch {
        // CSS follows the system setting when storage is unavailable.
      }
    };
    apply();
    window.addEventListener("storage", (event) => {
      if (event.key === ${JSON.stringify(THEME_STORAGE_KEY)} || event.key === null) apply();
    });
  })();`;

  return <script dangerouslySetInnerHTML={{ __html: source }} />;
}
