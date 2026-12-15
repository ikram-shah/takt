// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// node tests/run-baseline.mjs <core.wasm> : Takt off vs on for every scenario.
// Fails if Takt (the core) lets any problem through that the Takt-off model would.
import { readFile } from "node:fs/promises";
import { loadCore, runScenario } from "../public/js/core.js";
import { withoutTakt, compare } from "../public/js/baseline.js";
const core = await loadCore(new Uint8Array(await readFile(process.argv[2])));
const v = JSON.parse(await readFile(new URL("../public/vectors/scenarios.json", import.meta.url)));
let bad = 0, offTotal = 0;
for (const sc of v.scenarios) {
  const on = runScenario(core, v.config, sc), off = withoutTakt(sc, v.config);
  const c = compare(on, off, v.config); offTotal += c.off;
  if (c.on) bad++;
  console.log(`${c.on ? "FAIL" : "ok  "} ${sc.id.padEnd(15)} without Takt: ${c.off} problem(s) through · with Takt: ${c.on}`);
}
console.log(`total without Takt: ${offTotal}; scenarios where Takt let one through: ${bad}`);
process.exit(bad ? 1 : 0);
