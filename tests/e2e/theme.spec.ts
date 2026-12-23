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
  const picker = page.getByRole("combobox", { name: "Тема" });
  await expect(picker).toHaveValue("system");
  await expect(root).toHaveCSS("color-scheme", "dark");

  for (const theme of ["light", "dark"] as const) {
    await picker.selectOption(theme);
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
  await expect(picker).toHaveValue("dark");

  const secondTab = await page.context().newPage();
  await secondTab.goto("/");
  const secondPicker = secondTab.getByRole("combobox", { name: "Тема" });
  await expect(secondPicker).toHaveValue("dark");
  await picker.selectOption("light");
  await expect(secondPicker).toHaveValue("light");
  await picker.selectOption("dark");
  await secondTab.close();

  // The head script must apply the saved theme without waiting for React.
  await page.route("**/_next/static/**/*.js", (route) => route.abort());
  await page.reload();
  await expect(root).toHaveCSS("color-scheme", "dark");
});
