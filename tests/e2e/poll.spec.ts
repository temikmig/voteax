import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { PNG } from "pngjs";
import jsQR from "jsqr";

const origin = "http://127.0.0.1:13108";
const longOptions = [
  "Провести встречу и разобрать первый вариант",
  "Собрать мнения и обсудить их на будущей неделе",
  "Провести эксперимент с несколькими командами",
  "Сохранить текущий план до конца квартала",
  "Подождать обратной связи и вернуться к вопросу",
  "Обсудить предложение со всеми участниками",
];

type Poll = { code: string; question: string };

async function enterQuestion(page: Page, question: string) {
  await page.goto(origin);
  await expect(page.locator("form")).toHaveAttribute("aria-busy", "false");
  const field = page.getByRole("textbox", { name: "Вопрос", exact: true });
  await field.fill(question);
  await expect(field).toHaveValue(question);
}
async function createPoll(
  page: Page,
  options = ["Первый вариант", "Второй вариант"],
): Promise<Poll> {
  const question = `Проверка опроса ${Date.now()} ${Math.random().toString(36).slice(2, 8)}`;
  await enterQuestion(page, question);
  for (let i = 0; i < options.length; i++) {
    if (i >= 2)
      await page.getByRole("button", { name: "Добавить вариант" }).click();
    await page
      .getByRole("textbox", { name: `Вариант ${i + 1}` })
      .fill(options[i]);
  }
  await page.getByRole("button", { name: "Создать опрос" }).click();
  await page.waitForURL(/\/host\/[^/?#]+$/);
  const code = new URL(page.url()).pathname.split("/").pop()!;
  await page.getByRole("heading", { name: question }).waitFor();
  return { code, question };
}

async function fixture(action: "expire" | "delete", code: string) {
  execFileSync(
    "uv",
    [
      "run",
      "--locked",
      "--project",
      "apps/api",
      "python",
      "scripts/e2e_fixture.py",
      action,
      code,
    ],
    {
      stdio: "pipe",
    },
  );
}

function checkHydration(...pages: Page[]) {
  let failed = false;
  for (const page of pages) {
    page.on("pageerror", () => {
      failed = true;
    });
    page.on("console", (message) => {
      if (
        message.type() === "error" &&
        /hydration|Hydrate|React error #(?:418|423|425)/i.test(message.text())
      )
        failed = true;
    });
  }
  return () =>
    expect(
      failed,
      "Страница не должна выдавать ошибки JavaScript или гидратации",
    ).toBe(false);
}

async function noOverflow(page: Page) {
  const dimensions = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    client: document.documentElement.clientWidth,
  }));
  expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.client + 1);
}

test("lifecycle survives isolated viewers, lost vote response, reload, duplicate tabs, and close", async ({
  browser,
}) => {
  const hostContext = await browser.newContext();
  const projectorContext = await browser.newContext();
  const firstContext = await browser.newContext();
  const secondContext = await browser.newContext();
  const host = await hostContext.newPage();
  const projector = await projectorContext.newPage();
  const first = await firstContext.newPage();
  const second = await secondContext.newPage();
  const expectHealthy = checkHydration(host, projector, first, second);
  const poll = await createPoll(host);
  await projector.goto(`${origin}/screen/${poll.code}`);
  await first.goto(`${origin}/v/${poll.code}`);
  await second.goto(`${origin}/v/${poll.code}`);
  await host.getByRole("button", { name: "Начать голосование" }).click();
  // The UI intentionally pauses live polling on pages that are not visible.
  await first.bringToFront();
  await first.getByRole("radio", { name: "Первый вариант" }).check();
  let committedBeforeLoss = false;
  await first.route(`**/api/v1/polls/${poll.code}/votes`, async (route) => {
    const response = await route.fetch();
    committedBeforeLoss = response.status() === 201;
    await route.abort("failed");
  });
  await first.getByRole("button", { name: "Проголосовать" }).click();
  await first.getByText("Ваш голос за «Первый вариант» учтён.").waitFor();
  expect(committedBeforeLoss).toBe(true);
  await first.unroute(`**/api/v1/polls/${poll.code}/votes`);
  await first.reload();
  await first.getByText("Ваш голос за «Первый вариант» учтён.").waitFor();
  const duplicate = await firstContext.newPage();
  await duplicate.goto(`${origin}/v/${poll.code}`);
  await duplicate.getByText("Ваш голос за «Первый вариант» учтён.").waitFor();
  await second.bringToFront();
  await second.getByRole("radio", { name: "Второй вариант" }).check();
  await second.getByRole("button", { name: "Проголосовать" }).click();
  await second.getByText("Ваш голос за «Второй вариант» учтён.").waitFor();
  await projector.bringToFront();
  await projector.getByText("2 голоса", { exact: true }).waitFor();
  await host.getByRole("button", { name: "Завершить голосование" }).click();
  await host
    .getByRole("dialog")
    .getByRole("button", { name: "Завершить", exact: true })
    .click();
  await projector.bringToFront();
  await projector.getByText("Голосование завершено").waitFor();
  const late = await (await browser.newContext()).newPage();
  await late.goto(`${origin}/v/${poll.code}`);
  await late.getByText("Голосование завершено").waitFor();
  await expect(late.getByRole("button", { name: "Проголосовать" })).toHaveCount(
    0,
  );
  const results = await projector.request.get(
    `${origin}/api/v1/polls/${poll.code}/results`,
  );
  expect(
    (await results.json()).options.map(
      (option: { count: number }) => option.count,
    ),
  ).toEqual([1, 1]);
  expectHealthy();
  await hostContext.close();
  await projectorContext.close();
  await firstContext.close();
  await secondContext.close();
  await late.context().close();
});

test("closed, expired and deleted polls present stable unavailable states", async ({
  browser,
}) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  const expired = await createPoll(page);
  await fixture("expire", expired.code);
  await page.goto(`${origin}/v/${expired.code}`);
  await page.getByText("Опрос пока недоступен").waitFor();
  const deleted = await createPoll(page);
  await fixture("delete", deleted.code);
  await page.goto(`${origin}/v/${deleted.code}`);
  await page.getByText("Опрос пока недоступен").waitFor();
  await context.close();
});

test("six long options reflow at required sizes and remain keyboard operable", async ({
  browser,
}) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  await enterQuestion(page, "Задача переноса строк на узком экране");
  for (let i = 0; i < longOptions.length; i++) {
    if (i >= 2)
      await page.getByRole("button", { name: "Добавить вариант" }).click();
    await page
      .getByRole("textbox", { name: `Вариант ${i + 1}` })
      .fill(longOptions[i]);
  }
  for (const viewport of [
    { width: 320, height: 800 },
    { width: 390, height: 844 },
    { width: 1366, height: 768 },
    { width: 1920, height: 1080 },
  ]) {
    await page.setViewportSize(viewport);
    await noOverflow(page);
  }
  await page.setViewportSize({ width: 320, height: 800 });
  await page.getByLabel("Вопрос", { exact: true }).focus();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("textbox", { name: "Вариант 1" })).toBeFocused();
  const previewButton = page.getByRole("button", { name: "Предпросмотр" });
  await previewButton.focus();
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Скрыть предпросмотр" }).waitFor();
  await page.getByRole("button", { name: "Создать опрос" }).click();
  await page.waitForURL(/\/host\/[^/?#]+$/);
  const code = new URL(page.url()).pathname.split("/").pop()!;
  await page.getByRole("button", { name: "Начать голосование" }).click();
  const voter = await context.newPage();
  const expectHealthy = checkHydration(voter);
  await voter.goto(`${origin}/v/${code}`);
  const radios = voter
    .getByRole("group", { name: "Варианты ответа" })
    .getByRole("radio");
  await expect(radios).toHaveCount(6);
  await expect(radios.first()).toBeEnabled();
  await radios.first().focus();
  await expect(radios.first()).toBeFocused();
  await voter.keyboard.press("Space");
  await expect(radios.first()).toBeChecked();
  await voter.keyboard.press("ArrowRight");
  await expect(radios.nth(1)).toBeChecked();
  for (const viewport of [
    { width: 320, height: 800 },
    { width: 390, height: 844 },
    { width: 1366, height: 768 },
    { width: 1920, height: 1080 },
  ]) {
    await voter.setViewportSize(viewport);
    await noOverflow(voter);
  }
  await voter.setViewportSize({ width: 320, height: 800 });
  const baseFont = await voter.evaluate(() =>
    parseFloat(getComputedStyle(document.documentElement).fontSize),
  );
  await voter.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  await expect
    .poll(() =>
      voter.evaluate(() =>
        parseFloat(getComputedStyle(document.documentElement).fontSize),
      ),
    )
    .toBe(baseFont * 2);
  await noOverflow(voter);
  await voter.evaluate(() => {
    document.documentElement.style.fontSize = "";
  });
  await new AxeBuilder({ page: voter })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze()
    .then((r) => expect(r.violations).toEqual([]));
  expectHealthy();
  await voter.screenshot({
    path: test.info().outputPath("safe-voter-responsive.png"),
    fullPage: true,
  });
  await context.close();
});

test("main flows pass axe WCAG checks and rendered projector QR decodes to the public URL", async ({
  browser,
}) => {
  const context = await browser.newContext({
    viewport: { width: 1366, height: 768 },
  });
  const page = await context.newPage();
  const poll = await createPoll(page, longOptions);
  await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze()
    .then((r) => expect(r.violations).toEqual([]));
  await page.getByRole("button", { name: "Начать голосование" }).click();
  const projector = await context.newPage();
  await projector.setViewportSize({ width: 1920, height: 1080 });
  await projector.goto(`${origin}/screen/${poll.code}`);
  const qr = projector.locator("svg").filter({
    has: projector.locator("title", { hasText: "QR-код для голосования" }),
  });
  await expect(qr).toBeVisible();
  await expect(
    projector.getByText(longOptions[5], { exact: true }),
  ).toBeVisible();
  await noOverflow(projector);
  const frame = qr.locator("..");
  for (const viewport of [
    { width: 320, height: 800 },
    { width: 1920, height: 1080 },
  ]) {
    await projector.setViewportSize(viewport);
    await noOverflow(projector);
    const png = PNG.sync.read(await frame.screenshot());
    const decoded = jsQR(
      new Uint8ClampedArray(png.data),
      png.width,
      png.height,
    );
    expect(decoded?.data).toBe(`${origin}/v/${poll.code}`);
  }
  await projector.screenshot({
    path: test.info().outputPath("safe-projector.png"),
    fullPage: true,
  });
  await new AxeBuilder({ page: projector })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze()
    .then((r) => expect(r.violations).toEqual([]));
  await context.close();
});

test("loading and retry are visible and poll metadata is neutral", async ({
  browser,
}) => {
  const hostContext = await browser.newContext();
  const host = await hostContext.newPage();
  const poll = await createPoll(host);
  const viewerContext = await browser.newContext();
  const viewer = await viewerContext.newPage();
  let first = true;
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await viewer.route(`**/api/v1/polls/${poll.code}/results`, async (route) => {
    if (!first) return route.continue();
    first = false;
    await gate;
    await route.fulfill({
      status: 503,
      json: { status: 503, code: "service_unavailable", request_id: "fixture" },
    });
  });
  try {
    await viewer.goto(`${origin}/v/${poll.code}`);
    await expect(viewer.getByText("Загружаем опрос…")).toBeVisible();
    await expect(viewer.locator('meta[name="robots"]')).toHaveAttribute(
      "content",
      /noindex/,
    );
    expect(await viewer.title()).not.toContain(poll.question);
  } finally {
    release();
  }
  await expect(viewer.getByRole("alert")).toBeVisible();
  await viewer.getByRole("button", { name: "Повторить", exact: true }).click();
  await expect(
    viewer.getByRole("heading", { name: poll.question }),
  ).toBeVisible();
  await viewerContext.close();
  await hostContext.close();
});
