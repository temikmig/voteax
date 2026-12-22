/* Real browser screen-delay samples and portfolio captures for the local stand. */
for (const name of Object.keys(process.env)) {
  if (/^(?:https?_proxy|all_proxy|no_proxy|node_use_env_proxy)$/i.test(name))
    delete process.env[name];
}
const { randomUUID } = require("node:crypto");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs/promises");
const { tmpdir } = require("node:os");
const path = require("node:path");
const { performance } = require("node:perf_hooks");
const { parseArgs } = require("node:util");
const { chromium } = require("@playwright/test");

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const question = "Что разберём на следующей встрече?";
const choices = ["Транзакции", "Индексы", "Очереди"];
const sampleCount = 100;

function loopback(value) {
  const parsed = new URL(value);
  if (
    parsed.protocol !== "http:" ||
    parsed.hostname !== "127.0.0.1" ||
    !parsed.port ||
    value !== parsed.origin
  )
    throw new Error("Укажите точный локальный origin http://127.0.0.1:PORT");
  return parsed.origin;
}

function percentile(values, rank) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.max(0, Math.ceil(sorted.length * rank) - 1)];
}

function localApi(origin) {
  async function send(apiPath, { body, cookie, headers } = {}) {
    const response = await fetch(origin + "/api/v1" + apiPath, {
      ...(body === undefined
        ? {}
        : { method: "POST", body: JSON.stringify(body) }),
      headers: {
        origin,
        "content-type": "application/json",
        "x-poll-client": "voteax-web",
        ...(cookie ? { cookie } : {}),
        ...headers,
      },
      redirect: "error",
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) {
      await response.body?.cancel();
      throw new Error("Локальный API вернул " + response.status);
    }
    return {
      cookies: response.headers
        .getSetCookie()
        .map((entry) => entry.split(";", 1)[0]),
      data: response.status === 204 ? undefined : await response.json(),
      status: response.status,
    };
  }
  async function session() {
    const opened = await send("/session", { body: {} });
    if (opened.cookies.length !== 1)
      throw new Error("Локальная сессия не создана");
    return opened.cookies[0];
  }
  async function fixture(title, labels) {
    const created = await send("/polls", {
      body: { question: title, options: labels },
      cookie: await session(),
      headers: { "idempotency-key": randomUUID() },
    });
    const code = created.data.code;
    if (!/^[A-Z0-9]{10}$/.test(code) || created.status !== 201)
      throw new Error("Неверная квитанция создания тестового опроса");
    const opened = await send("/polls/" + code + "/host/open", {
      cookie: created.cookies.join("; "),
      body: {},
    });
    if (opened.data.state !== "open")
      throw new Error("Тестовый опрос не открыт");
    return { code, options: opened.data.options };
  }
  async function vote(poll, cookie, option) {
    const requestStart = performance.now();
    const response = await send("/polls/" + poll.code + "/votes", {
      cookie,
      body: { option_id: poll.options[option].id },
    });
    if (
      response.status !== 201 ||
      response.data.option_id !== poll.options[option].id
    )
      throw new Error("Квитанция не совпадает с тестовым голосом");
    return { receiptAt: performance.now(), requestStart };
  }
  return { send, session, fixture, vote };
}

async function newPage(browser, origin, viewport) {
  const context = await browser.newContext({ viewport, locale: "ru-RU" });
  await context.route("**/*", (route) =>
    new URL(route.request().url()).origin === origin
      ? route.continue()
      : route.abort(),
  );
  return context.newPage();
}

function backgroundReads(api, code) {
  const start = performance.now();
  const pending = new Set();
  const outcomes = { requests: 0, success: 0, errors: 0, skipped: 0 };
  const timer = setInterval(() => {
    const due =
      Math.floor((performance.now() - start) / 20) -
      outcomes.requests -
      outcomes.skipped;
    if (due <= 0) return;
    outcomes.skipped += Math.max(0, due - 1);
    if (pending.size >= 32) {
      outcomes.skipped += 1;
      return;
    }
    outcomes.requests += 1;
    const task = api
      .send("/polls/" + code + "/results")
      .then(
        () => {
          outcomes.success += 1;
        },
        () => {
          outcomes.errors += 1;
        },
      )
      .finally(() => pending.delete(task));
    pending.add(task);
  }, 10);
  return async () => {
    clearInterval(timer);
    const seconds = (performance.now() - start) / 1000;
    await Promise.all(pending);
    return { ...outcomes, seconds, achievedRps: outcomes.requests / seconds };
  };
}

async function screenDelay(browser, origin, api, resultsPath) {
  const labels = ["Контрольный вариант", "Второй вариант", "Третий вариант"];
  const poll = await api.fixture(
    "Локальный замер обновления проектора",
    labels,
  );
  const cookies = [];
  for (let index = 0; index < sampleCount; index += 1)
    cookies.push(await api.session());
  const page = await newPage(browser, origin, { width: 1366, height: 768 });
  await page.goto(origin + "/screen/" + poll.code);
  const counter = page
    .getByRole("listitem")
    .filter({ hasText: labels[0] })
    .locator("[class*='_count']");
  await counter.waitFor({ timeout: 15_000 });
  if ((await counter.textContent()) !== "0")
    throw new Error("Тестовый начальный счётчик неверен");
  const selector = await counter.evaluate(
    (element) => "." + element.classList[0],
  );
  const ledger = resultsPath.replace(/\.json$/, ".samples.jsonl");
  await fs.writeFile(ledger, "", { flag: "wx" });
  const stop = backgroundReads(api, poll.code);
  const samples = [];
  let traffic;
  try {
    await wait(30_000);
    for (let index = 0; index < sampleCount; index += 1) {
      const target = index + 1;
      const seen = page
        .waitForFunction(
          ({ selector, target }) =>
            Number(document.querySelector(selector)?.textContent) === target,
          { selector, target },
          { timeout: 15_000 },
        )
        .then(() => performance.now());
      const [receipt, seenAt] = await Promise.all([
        api.vote(poll, cookies[index], 0),
        seen,
      ]);
      const sample = {
        vote: target,
        latencyMs: Math.max(0, seenAt - receipt.receiptAt),
        receiptMs: receipt.receiptAt - receipt.requestStart,
      };
      samples.push(sample);
      await fs.appendFile(ledger, JSON.stringify(sample) + "\n");
      if (target % 20 === 0)
        console.log("Пройдено проб " + target + " из " + sampleCount);
    }
  } finally {
    traffic = await stop();
    await page.context().close();
  }
  const final = await api.send("/polls/" + poll.code + "/results");
  if (
    final.data.total !== sampleCount ||
    final.data.options[0]?.count !== sampleCount
  )
    throw new Error("Проверка итогового счётчика не пройдена");
  const delays = samples.map(({ latencyMs }) => latencyMs);
  const value = {
    methodology:
      "Node monotonic timestamp after receipt JSON and Chrome DOM wait; one control receipt at a time; planned 50 background GET/s",
    completed: samples.length,
    medianMs: percentile(delays, 0.5),
    p95Ms: percentile(delays, 0.95),
    maxMs: Math.max(...delays),
    integrity: { expected: sampleCount, total: final.data.total },
    traffic,
    samples,
  };
  await fs.writeFile(resultsPath, JSON.stringify(value, null, 2) + "\n");
  console.log("p95 обновления " + value.p95Ms.toFixed(1) + " мс");
}

async function recordWave(page, api, poll, cookies, output) {
  const temp = await fs.mkdtemp(path.join(tmpdir(), "voteax-recording-"));
  const latencies = [];
  let burst;
  let frameCount = 0;
  let start;
  async function sendWave() {
    const fired = performance.now();
    await Promise.all(
      cookies.map(async (cookie, index) => {
        await wait(fired + index * 100 - performance.now());
        const accepted = await api.vote(poll, cookie, index % 3);
        latencies.push(accepted.receiptAt - accepted.requestStart);
      }),
    );
  }
  try {
    await page.evaluate(() => {
      const meter = document.createElement("aside");
      meter.dataset.recording = "local-wave";
      meter.style.cssText =
        "position:fixed;bottom:2.6rem;left:2rem;color:#f8f6f1;background:#272321;border:1px solid #82756e;padding:.8rem 1rem;border-radius:.5rem;font:600 16px system-ui;max-width:48rem";
      document.body.append(meter);
    });
    const files = [];
    start = performance.now();
    while (performance.now() - start < 35_000) {
      const now = performance.now();
      if (!burst && now - start >= 7_000) {
        burst = sendWave().then(
          () => null,
          (error) => error,
        );
      }
      const elapsed = (now - start) / 1000;
      const title = burst
        ? "Квитанции волны: " + latencies.length + " из " + cookies.length
        : "Подготовка волны: 50 новых сессий за 5 с";
      const p95 = latencies.length
        ? " · p95 запросов " + percentile(latencies, 0.95).toFixed(1) + " мс"
        : "";
      await page.locator("[data-recording='local-wave']").evaluate(
        (node, value) => {
          node.textContent = value;
        },
        "Локальный прогон · " + elapsed.toFixed(1) + " с · " + title + p95,
      );
      const frame = "frame-" + String(frameCount).padStart(4, "0") + ".jpg";
      await page.screenshot({
        path: path.join(temp, frame),
        type: "jpeg",
        quality: 87,
      });
      files.push({ frame, time: now });
      frameCount += 1;
      await wait(Math.max(0, now + 250 - performance.now()));
    }
    const error = await burst;
    if (error) throw error;
    if (latencies.length !== cookies.length)
      throw new Error("Запись не содержит полной волны");
    const ended = performance.now();
    const concat = files
      .map(
        ({ frame, time }, index) =>
          "file '" +
          frame +
          "'\nduration " +
          (((files[index + 1]?.time ?? ended) - time) / 1000).toFixed(6),
      )
      .concat("file '" + files.at(-1).frame + "'")
      .join("\n");
    await fs.writeFile(path.join(temp, "frames.txt"), concat + "\n");
    execFileSync(
      "ffmpeg",
      [
        "-hide_banner",
        "-n",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        path.join(temp, "frames.txt"),
        "-r",
        "12",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        path.join(output, "vote-wave.mp4"),
      ],
      { stdio: "inherit" },
    );
    await fs.writeFile(
      path.join(output, "vote-wave.json"),
      JSON.stringify(
        {
          capture:
            "Real projector during a separate local illustrative wave, frame timing from monotonic clock",
          durationSeconds: (ended - start) / 1000,
          plannedVotes: cookies.length,
          receipts: latencies.length,
          p95Ms: percentile(latencies, 0.95),
          receiptDurationsMs: latencies,
        },
        null,
        2,
      ) + "\n",
    );
  } finally {
    await fs.rm(temp, { recursive: true, force: true });
  }
}

async function media(browser, origin, api, output) {
  const host = await newPage(browser, origin, { width: 1366, height: 900 });
  const projector = await newPage(browser, origin, {
    width: 1280,
    height: 720,
  });
  const phone = await newPage(browser, origin, { width: 390, height: 844 });
  await host.goto(origin);
  await host.locator("form[aria-busy='false']").waitFor();
  await host
    .getByRole("textbox", { name: "Вопрос", exact: true })
    .fill(question);
  for (let index = 0; index < choices.length; index += 1) {
    if (index >= 2)
      await host.getByRole("button", { name: "Добавить вариант" }).click();
    await host
      .getByRole("textbox", { name: "Вариант " + (index + 1) })
      .fill(choices[index]);
  }
  await host.evaluate(() => document.fonts.ready);
  await host.screenshot({
    path: path.join(output, "editor.png"),
    animations: "disabled",
  });
  await host.getByRole("button", { name: "Создать опрос" }).click();
  await host.waitForURL(/\/host\/[A-Z0-9]{10}$/);
  const code = new URL(host.url()).pathname.split("/").pop();
  await host.getByRole("button", { name: "Начать голосование" }).click();
  await host.getByRole("button", { name: "Завершить голосование" }).waitFor();
  const poll = {
    code,
    options: (await api.send("/polls/" + code)).data.options,
  };
  await phone.goto(origin + "/v/" + code);
  const role = phone.getByRole("radio", { name: "Индексы" });
  await phone.waitForFunction(() =>
    Array.from(document.querySelectorAll("input[type=radio]")).some(
      (radio) => !radio.disabled,
    ),
  );
  await role.check();
  await phone.getByRole("button", { name: "Проголосовать" }).click();
  await phone.getByText("Ваш голос за «Индексы» учтён.").waitFor();
  for (let index = 0; index < 23; index += 1)
    await api.vote(poll, await api.session(), [0, 1, 1, 2][index % 4]);
  await projector.goto(origin + "/screen/" + code);
  await projector.getByText("24 голоса", { exact: true }).waitFor();
  await phone.getByText("24 голоса", { exact: true }).waitFor();
  await Promise.all(
    [projector, phone].map((page) => page.evaluate(() => document.fonts.ready)),
  );
  await projector.screenshot({
    path: path.join(output, "projector.png"),
    animations: "disabled",
  });
  await phone.screenshot({
    path: path.join(output, "phone.png"),
    animations: "disabled",
  });
  const cookies = [];
  for (let index = 0; index < 50; index += 1) cookies.push(await api.session());
  await recordWave(projector, api, poll, cookies, output);
  const final = await api.send("/polls/" + poll.code + "/results");
  if (final.data.total !== 74)
    throw new Error("Итог демонстрационной волны не совпал с записями");
  await Promise.all(
    [host, projector, phone].map((page) => page.context().close()),
  );
}

async function main() {
  const { values } = parseArgs({
    options: {
      origin: { type: "string" },
      output: { type: "string" },
      "screen-delay": { type: "boolean" },
      media: { type: "boolean" },
    },
  });
  const origin = loopback(values.origin);
  if (!values.output || (!values["screen-delay"] && !values.media))
    throw new Error(
      "Укажите --output и хотя бы один режим --screen-delay или --media",
    );
  const output = path.resolve(values.output);
  await fs.mkdir(output, { recursive: true });
  const executablePath = process.env.VOTEAX_E2E_CHROMIUM;
  const browser = await chromium.launch({
    args: ["--no-proxy-server"],
    ...(executablePath ? { executablePath } : {}),
  });
  const api = localApi(origin);
  try {
    if (values["screen-delay"])
      await screenDelay(
        browser,
        origin,
        api,
        path.join(output, "screen-delay.json"),
      );
    if (values.media) await media(browser, origin, api, output);
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  // Avoid printing Playwright call log, which may contain a private navigation.
  console.error(error.message.split("\n", 1)[0]);
  process.exitCode = 1;
});
