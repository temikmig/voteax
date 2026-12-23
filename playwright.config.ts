import { defineConfig, devices } from "@playwright/test";

const chromium = process.env.VOTEAX_E2E_CHROMIUM;

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 1,
  updateSnapshots: "none",
  reporter: process.env.CI ? "./scripts/e2e-reporter.ts" : "line",
  use: {
    baseURL: "http://127.0.0.1:13108",
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        ...(chromium && { launchOptions: { executablePath: chromium } }),
      },
    },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
  ],
  webServer: {
    command: "uv run --locked --project apps/api python scripts/e2e_server.py",
    url: "http://127.0.0.1:13108/api/v1/health/ready",
    gracefulShutdown: { signal: "SIGTERM", timeout: 10_000 },
    timeout: 90_000,
    reuseExistingServer: false,
  },
});
