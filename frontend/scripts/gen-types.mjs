// Generates src/lib/types.ts from the backend's Pydantic contract.
// Usage: node scripts/gen-types.mjs [--check]
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const OUT = new URL("../src/lib/types.ts", import.meta.url);
const BACKEND = fileURLToPath(new URL("../../backend", import.meta.url));
const HEADER = "// Generated from backend/src/anupalan/contract.py by `npm run gen:types`. Do not edit.\n\n";

const schema = JSON.parse(
  execFileSync("uv", ["run", "--project", BACKEND, "python", "-m", "anupalan.schema"], { encoding: "utf8" }),
);
const ts = await compile(schema, "Contract", {
  bannerComment: "",
  unreachableDefinitions: true,
  additionalProperties: false,
  style: { semi: true, printWidth: 120 },
});
const source =
  HEADER +
  ts
    .replace(/^export interface Contract \{[^}]*\}\n/m, "")
    .replace(/\n? \*\n \* This interface was referenced by `Contract`'s JSON-Schema\n \* via the `definition` "\w+"\./g, "")
    .replace(/\/\*\*\n \* This interface was referenced by `Contract`'s JSON-Schema\n \* via the `definition` "\w+"\.\n \*\/\n/g, "")
    .replace(/\n{3,}/g, "\n\n");

if (process.argv.includes("--check")) {
  // Git may check the file out with CRLF line endings on Windows.
  if (readFileSync(OUT, "utf8").replace(/\r\n/g, "\n") !== source) {
    console.error("src/lib/types.ts is out of date with the backend contract. Run `npm run gen:types`.");
    process.exit(1);
  }
} else {
  writeFileSync(OUT, source);
}
