import http from "k6/http";
import exec from "k6/execution";
import { Counter, Trend } from "k6/metrics";

const plan = JSON.parse(open(__ENV.VOTEAX_LOAD_PLAN));
if (!/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(plan.origin))
  throw new Error("Only a loopback stand is permitted");
if (!/^[A-Z0-9]{10}$/.test(plan.code)) throw new Error("Invalid poll code");
const base = plan.origin + "/api/v1/polls/" + plan.code;
const headers = {
  Origin: plan.origin,
  "X-Poll-Client": "voteax-web",
  "Content-Type": "application/json",
};
const resultMs = new Trend("result_ms", true);
const resultPeakMs = new Trend("result_peak_ms", true);
const voteMs = new Trend("vote_ms", true);
const errors = new Counter("unexpected");
const attempts = new Counter("measured_attempts");
const reads = new Counter("result_attempts");
const writes = new Counter("vote_attempts");
const readsOk = new Counter("result_ok");
const reads429 = new Counter("result_429");
const readsOther4xx = new Counter("result_other_4xx");
const reads5xx = new Counter("result_5xx");
const readsOther = new Counter("result_other");
const extraVoteSlots = new Counter("extra_vote_slots");
const extraReadSlots = new Counter("extra_read_slots");

const arrival = (name, rate, length, start, unit = "1s") => ({
  executor: "constant-arrival-rate",
  exec: name,
  rate,
  timeUnit: unit,
  duration: length + "s",
  startTime: start + "s",
  preAllocatedVUs: Math.min(96, rate),
  maxVUs: Math.max(100, Math.min(400, rate * 2)),
  gracefulStop: "5s",
});
const once = (name, start) => ({
  executor: "shared-iterations",
  exec: name,
  iterations: 1,
  vus: 1,
  maxDuration: "15s",
  startTime: start + "s",
});
const phases = {};
const t = plan.warmup;
if (t) phases.warm = arrival("warm", 10, t, 0);
if (plan.readerRate)
  phases.read = arrival("read", plan.readerRate, plan.readSeconds, t);
if (plan.votes.length)
  phases.vote = arrival(
    "vote",
    plan.votes.length / 5,
    5,
    t + (plan.profile === "mixed" ? plan.voteOffset : 0),
    "1s",
  );
if (plan.profile === "mixed") phases.close = once("close", t + plan.closeAt);
if (plan.profile === "race") {
  phases.close = once("close", t + 4.9);
  phases.replay = once("replay", t + 8);
}
export const options = {
  scenarios: phases,
  maxRedirects: 0,
  summaryTrendStats: ["avg", "med", "p(95)", "p(99)", "max"],
  systemTags: ["status", "method", "name", "scenario"],
};
function audit(kind, status, extra = {}) {
  console.log(JSON.stringify({ kind, status, ...extra }));
}
function record(result, ok) {
  attempts.add(1);
  errors.add(ok ? 0 : 1, { status: String(result.status) });
}
function post(path, body, cookie, name) {
  return http.post(base + path, JSON.stringify(body), {
    headers: { ...headers, Cookie: cookie },
    tags: { name },
    timeout: "5s",
  });
}
export function warm() {
  if (exec.scenario.iterationInTest >= 10 * plan.warmup) return;
  http.get(base + "/results", { tags: { name: "warm" }, timeout: "5s" });
}
export function read() {
  if (exec.scenario.iterationInTest >= plan.readerRate * plan.readSeconds) {
    extraReadSlots.add(1);
    return;
  }
  const second = exec.instance.currentTestRunDuration / 1000;
  const result = http.get(base + "/results", {
    tags: { name: "results" },
    timeout: "5s",
  });
  record(result, result.status === 200);
  reads.add(1, { status: String(result.status) });
  if (result.status === 200) {
    resultMs.add(result.timings.duration);
    if (
      plan.profile === "mixed" &&
      second >= t + plan.voteOffset &&
      second < t + plan.voteOffset + 5
    ) {
      resultPeakMs.add(result.timings.duration);
    }
    readsOk.add(1);
  } else if (result.status === 429) reads429.add(1);
  else if (result.status >= 400 && result.status < 500) readsOther4xx.add(1);
  else if (result.status >= 500) reads5xx.add(1);
  else readsOther.add(1);
}
export function vote() {
  const index = exec.scenario.iterationInTest;
  if (index >= plan.votes.length) {
    extraVoteSlots.add(1);
    return;
  }
  const { cookie, option } = plan.votes[index];
  const start = exec.instance.currentTestRunDuration;
  const result = post("/votes", { option_id: option }, cookie, "vote");
  const valid = result.status === 201 && result.json("option_id") === option;
  const conflict =
    plan.profile === "race" &&
    result.status === 409 &&
    result.json("code") === "poll_not_open";
  record(result, valid || conflict);
  writes.add(1);
  if (valid) voteMs.add(result.timings.duration);
  audit("vote", result.status, {
    index,
    valid,
    conflict,
    offset_ms: start,
    duration_ms: result.timings.duration,
  });
}
export function close() {
  const start = exec.instance.currentTestRunDuration;
  const result = post("/host/close", {}, plan.host, "close");
  const finalized = result.status === 200 && result.json("state") === "closed";
  record(result, finalized);
  audit("close", result.status, {
    offset_ms: start,
    duration_ms: result.timings.duration,
    counts: finalized
      ? result.json("options").map((entry) => entry.count)
      : null,
  });
}
export function replay() {
  const snapshot = http.get(base + "/results", {
    tags: { name: "replay_setup" },
    timeout: "5s",
  });
  if (snapshot.status !== 200 || snapshot.json("state") !== "closed") {
    audit("replay_setup", snapshot.status, { completed: false });
    return;
  }
  const count = Math.ceil(snapshot.json("total") / 10);
  let sent = 0;
  for (let index = 0; index < plan.votes.length && sent < count; index++) {
    const { cookie, option } = plan.votes[index];
    const saved = http.get(base + "/me", {
      headers: { Cookie: cookie },
      tags: { name: "replay_lookup" },
      timeout: "5s",
    });
    if (saved.status !== 200 || saved.json()?.option_id !== option) continue;
    const start = exec.instance.currentTestRunDuration;
    const result = post("/votes", { option_id: option }, cookie, "replay");
    sent++;
    const valid = result.status === 200 && result.json("option_id") === option;
    record(result, valid);
    audit("replay", result.status, {
      index,
      valid,
      offset_ms: start,
      duration_ms: result.timings.duration,
    });
  }
  audit("replay_setup", snapshot.status, {
    completed: sent === count,
    planned: count,
    sent,
  });
}
export function handleSummary(data) {
  return { [__ENV.VOTEAX_LOAD_SUMMARY]: JSON.stringify(data) };
}
