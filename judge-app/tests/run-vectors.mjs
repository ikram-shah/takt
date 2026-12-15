// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// Usage: node tests/run-vectors.mjs <core.wasm> [vectors.json]
// Exits 1 if any step's reply or reason differs from the expected one.
import { readFileSync } from "node:fs";
import { loadCore, runAll } from "../public/js/core.js";
const wasm = process.argv[2] ?? "public/core/takt_core.wasm";
const vec = JSON.parse(readFileSync(process.argv[3] ?? "public/vectors/scenarios.json", "utf8"));
const core = await loadCore(readFileSync(wasm));
let fails = 0;
for (const r of runAll(core, vec)) {
  console.log(`${r.pass ? "PASS" : "FAIL"}  ${r.id}`);
  for (const x of r.rows) if (!x.pass) {
    fails++;
    console.log(`   t=${x.step.t} ${x.step.call}: expected ${x.step.expect}${x.step.why ? "/" + x.step.why : ""}, got ${x.got.reply}/${x.got.reason}`);
  }
}
console.log(fails ? `${fails} step(s) differ` : "all scenarios match");
process.exit(fails ? 1 : 0);
