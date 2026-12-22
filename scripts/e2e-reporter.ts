import { mkdirSync, writeFileSync } from "node:fs";
import { basename } from "node:path";
import type {
  FullResult,
  Reporter,
  TestCase,
  TestResult,
} from "@playwright/test/reporter";

export default class SafeReporter implements Reporter {
  private results: Array<Record<string, string | number>> = [];

  onTestEnd(test: TestCase, result: TestResult) {
    // Playwright's raw errors can contain private navigation URLs or request data.
    const project = test.parent.project()?.name ?? "unknown";
    const source = result.error?.location;
    this.results.push({
      project,
      title: test.title,
      status: result.status,
      durationMs: result.duration,
      ...(source && { source: basename(source.file), line: source.line }),
    });
    console.log(`[${project}] ${test.title}: ${result.status}`);
  }

  onEnd(result: FullResult) {
    mkdirSync("test-results", { recursive: true });
    writeFileSync(
      "test-results/safe-diagnostics.json",
      JSON.stringify({ status: result.status, tests: this.results }, null, 2),
    );
  }
}
