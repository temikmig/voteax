import assert from "node:assert/strict";
import { test } from "node:test";

import config from "./next.config.mjs";

test("the API rewrite preserves the API prefix and the rest of the path", async () => {
  const [rule] = await config.rewrites();
  assert.equal(rule.source, "/api/v1/:path*");
  assert.equal(new URL(rule.destination).pathname, "/api/v1/:path*");
});
