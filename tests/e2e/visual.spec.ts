import { expect, test, type Page } from "@playwright/test";

const code = "23456789AB";
const question = "Какой следующий шаг выберем для проекта?";
const options = [
  "Провести встречу и разобрать первый вариант",
  "Собрать мнения и обсудить их на будущей неделе",
  "Провести эксперимент с несколькими командами",
  "Сохранить текущий план до конца квартала",
  "Подождать обратной связи и вернуться к вопросу",
  "Обсудить предложение со всеми участниками",
];

test.beforeEach(({ browserName }) => {
  test.skip(
    browserName !== "chromium" ||
      process.platform !== "linux" ||
      process.arch !== "x64",
    "Pixel baselines use Chromium from the pinned Linux amd64 CI image",
  );
});

test.use({
  colorScheme: "light",
  deviceScaleFactor: 1,
  locale: "ru-RU",
  timezoneId: "UTC",
  reducedMotion: "reduce",
});

async function snapshot(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await expect(page).toHaveScreenshot(`safe-${name}.png`, {
    animations: "disabled",
    caret: "hide",
    fullPage: true,
  });
}

async function publicFixture(page: Page, state: "open" | "closed") {
  const counts = state === "open" ? [0, 0, 0, 0, 0, 0] : [1, 1, 1, 0, 0, 0];
  const choices = options.map((label, index) => ({
    id: `00000000-0000-4000-8000-00000000000${index + 1}`,
    label,
    count: counts[index],
  }));
  await page.route(`**/api/v1/polls/${code}/results`, (route) =>
    route.fulfill({
      json: {
        state,
        question,
        total: counts.reduce((total, count) => total + count, 0),
        options: choices,
      },
    }),
  );
  await page.route(`**/api/v1/polls/${code}/me`, (route) =>
    route.fulfill({
      json:
        state === "closed"
          ? {
              option_id: choices[0].id,
              created_at: "2026-01-02T09:00:00Z",
            }
          : null,
    }),
  );
}

test("editor preview on laptop", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/");
  await expect(page.locator("form")).toHaveAttribute("aria-busy", "false");
  await page
    .getByRole("textbox", { name: "Вопрос", exact: true })
    .fill(question);
  for (const [index, option] of options.entries()) {
    if (index >= 2)
      await page.getByRole("button", { name: "Добавить вариант" }).click();
    await page
      .getByRole("textbox", { name: `Вариант ${index + 1}` })
      .fill(option);
  }
  await page.getByRole("textbox", { name: `Вариант ${options.length}` }).blur();
  await snapshot(page, "editor-1366");
});

test("six long options on the smallest voter screen", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await publicFixture(page, "open");
  await page.goto(`/v/${code}`);
  const radios = page
    .getByRole("group", { name: "Варианты ответа" })
    .getByRole("radio");
  await expect(radios).toHaveCount(options.length);
  await expect(radios.first()).toBeEnabled();
  await radios.first().check();
  await snapshot(page, "voter-open-320");
});

test("closed results and receipt on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await publicFixture(page, "closed");
  await page.goto(`/v/${code}`);
  await expect(page.getByText(/Ваш голос/)).toBeVisible();
  await snapshot(page, "voter-closed-390");
});

test("closed results and long labels on the projector", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await publicFixture(page, "closed");
  await page.goto(`/screen/${code}`);
  await expect(page.getByText(options[5], { exact: true })).toBeVisible();
  await snapshot(page, "projector-1920");
});

test("open projector keeps the full voting QR in its frame", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await publicFixture(page, "open");
  await page.goto(`/screen/${code}`);
  const qr = page.locator("svg").filter({
    has: page.locator("title", { hasText: "QR-код для голосования" }),
  });
  await expect(qr).toBeVisible();
  await expect(
    page.getByRole("link", { name: new RegExp(code) }),
  ).toHaveAttribute("href", `http://127.0.0.1:13108/v/${code}`);
  await snapshot(page, "projector-open-1920");
});

test("dark mobile audience shows the chosen moon control", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await publicFixture(page, "open");
  await page.goto(`/v/${code}`);
  await expect(page.getByRole("radio", { name: options[0] })).toBeEnabled();
  const theme = page.getByRole("radiogroup", { name: "Тема" });
  await theme.getByRole("radio", { name: "Тёмная" }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await snapshot(page, "voter-dark-390");
});
