import { readFile, writeFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";
import { format, resolveConfig } from "prettier";

const snapshot = new URL("../contracts/openapi.json", import.meta.url);
const target = new URL("../apps/web/src/shared/api/schema.ts", import.meta.url);
const source = astToString(await openapiTS(snapshot));
const generated = await format(
  "// Сгенерировано из contracts/openapi.json. Обновление: pnpm contract:types.\n" +
    source,
  { ...(await resolveConfig(target)), filepath: target.pathname },
);
if (process.argv.includes("--check")) {
  let existing;
  try {
    existing = await readFile(target, "utf8");
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
  if (existing !== generated) {
    console.error("Типы API устарели. Запустите pnpm contract:types.");
    process.exitCode = 1;
  }
} else {
  await writeFile(target, generated, "utf8");
}
