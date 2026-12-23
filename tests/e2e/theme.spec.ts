import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("theme follows the system and preserves an accessible manual choice", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.locator("form")).toHaveAttribute("aria-busy", "false");
  await expect(page.locator('.wordmark img[alt=""]')).toHaveJSProperty(
    "naturalWidth",
    256,
  );
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute(
    "href",
    "/voteax-emblem.png",
  );

  const root = page.locator("html");
  const picker = page.getByRole("radiogroup", { name: "Тема" });
  const system = picker.getByRole("radio", { name: "Системная" });
  const light = picker.getByRole("radio", { name: "Светлая" });
  const dark = picker.getByRole("radio", { name: "Тёмная" });
  await expect(system).toBeChecked();
  await expect(root).toHaveCSS("color-scheme", "dark");

  await system.focus();
  await system.press("ArrowRight");
  await expect(light).toBeChecked();
  const activeGlyph = picker.locator("label:has(input:checked) svg");
  await expect(activeGlyph).toHaveCSS("animation-name", /settle-glyph/);

  for (const [theme, option] of [
    ["light", light],
    ["dark", dark],
  ] as const) {
    await option.check();
    await expect(root).toHaveCSS("color-scheme", theme);
    await expect(root).toHaveAttribute("data-theme", theme);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    expect(results.violations).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
  }

  await page.emulateMedia({ colorScheme: "light" });
  await page.reload();
  await expect(dark).toBeChecked();

  const secondTab = await page.context().newPage();
  await secondTab.goto("/");
  const secondPicker = secondTab.getByRole("radiogroup", { name: "Тема" });
  await expect(
    secondPicker.getByRole("radio", { name: "Тёмная" }),
  ).toBeChecked();
  await light.check();
  await expect(
    secondPicker.getByRole("radio", { name: "Светлая" }),
  ).toBeChecked();
  await system.check();
  await expect(system).toBeChecked();
  await expect(root).toHaveAttribute("data-theme", "system");
  await expect(root).toHaveCSS("color-scheme", "light");
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await expect(root).toHaveCSS("color-scheme", "dark");
  await dark.check();
  const indicatorDuration = await picker.evaluate(
    (group) => getComputedStyle(group, "::before").transitionDuration,
  );
  expect(Number.parseFloat(indicatorDuration)).toBeLessThan(0.001);
  await expect(activeGlyph).toHaveCSS("animation-name", "none");
  await secondTab.close();

  // The head script must override the opposite system preference before hydration.
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.route("**/_next/static/**/*.js", (route) => route.abort());
  await page.reload();
  await expect(root).toHaveCSS("color-scheme", "dark");
});
