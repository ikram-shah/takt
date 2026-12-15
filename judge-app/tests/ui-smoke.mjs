// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import { JSDOM } from "jsdom";
import { readFile } from "node:fs/promises";
// usage: node tests/ui-smoke.mjs <served-dir>/   (needs: npm i jsdom; dir = public + core/testcore.wasm + runs)
const root = process.argv[2];
const html = await readFile(root + "index.html", "utf8");
const dom = new JSDOM(html, { url: "https://example.test/?testcore=1" });
const w = dom.window;
Object.assign(globalThis, { document: w.document, location: w.location });
globalThis.fetch = async (p) => {
  try { const b = await readFile(root + p); return { ok: true, json: async () => JSON.parse(b), arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.length) }; }
  catch { return { ok: false, json: async () => { throw new Error("404 " + p); } }; }
};
await import(root + "js/app.js");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await sleep(300);
const $ = (s) => w.document.querySelector(s);
const click = (el) => el.dispatchEvent(new w.Event("click"));
const txt = (s) => $(s).textContent.replace(/\s+/g, " ").trim();
console.log("banner:", txt("#coreBanner"));
console.log("opens on:", $("#scenarioList button[aria-pressed=true]").dataset.id, "| off pressed:", $("#tOff").getAttribute("aria-pressed"), "| hint:", txt("#startHint"), "| cmp:", txt("#cmp"));
for (let i = 0; i < 2; i++) click($("#stepBtn"));
console.log("first run off rows:", [...w.document.querySelectorAll("#scTable tbody tr")].map((r) => r.textContent.replace(/\s+/g, " ").trim()));
click($("#tOn"));
console.log("hint after on:", JSON.stringify(txt("#startHint")));
// pick ai-release, step through
click($('#scenarioList button[data-id="ai-release"]'));
console.log("cmp:", txt("#cmp"));
for (let i = 0; i < 4; i++) { click($("#stepBtn")); console.log(" on step", i + 1, "| op:", txt("#opTry").slice(0, 140)); }
// off mode
click($("#tOff"));
console.log("offNote:", txt("#offNote").slice(0, 60), "| headers:", txt("#scTable thead"));
for (let i = 0; i < 4; i++) click($("#stepBtn"));
console.log("off rows:", [...w.document.querySelectorAll("#scTable tbody tr")].map((r) => r.textContent.replace(/\s+/g, " ").trim()));
click($("#tOn"));
// hung policy op screen
click($('#scenarioList button[data-id="hung-policy"]'));
for (let i = 0; i < 4; i++) click($("#stepBtn"));
console.log("hung op:", txt("#opTry"));
// own tab
const ev = (e) => click($(`#p-own [data-ev="${e}"]`));
ev("begin"); ev("noev"); console.log("own op:", txt("#opOwn").slice(0, 80));
ev("relai"); console.log("own after AI:", /Refused/.test(txt("#opOwn")));
click($("#opRelease")); console.log("own after op:", txt("#opOwn"));
console.log("own rows:", [...w.document.querySelectorAll("#ownTable tbody tr")].length);
// step contract panel: each scenario lights the row named by the core's reason
for (const id of ["clean", "missed-then-ok", "stale-sensor", "unsure", "retry-storm", "out-of-time", "hung-policy"]) {
  click($(`#scenarioList button[data-id="${id}"]`));
  const n = [...w.document.querySelectorAll("#contract tr[data-r]")].length;
  const hits = [];
  for (let k = 0; k < 12; k++) { click($("#stepBtn"));   // capped (round 9): with a reason no row is keyed to, the old loop never ended
    const h = $("#contract tr.hit"); if (h) hits.push(h.dataset.r); if (w.document.querySelectorAll("#scTable tbody tr").length >= 6 || !w.document.querySelectorAll("#scTable tbody tr").length) break; if (hits.length > 8) break; }
  console.log("contract", id, "rows", n, "lit:", [...new Set(hits)].join(","));
}
click($("#tOff")); console.log("contract hidden when off:", $("#contract").innerHTML === ""); click($("#tOn"));
// threshold dial: hidden unless runs/threshold_sweep_validation.json is present and well formed
{
  const d = $("#dial");
  console.log("dial hidden:", d.hidden, "| shown text:", d.hidden ? "" : txt("#dial").slice(0, 200));
  if (!d.hidden) {
    console.log("dial opens on:", txt("#dialVal"), "|", txt("#dLet"), "|", txt("#dPer"), "|", txt("#dGood"));
    const r = $("#dialIn"); r.value = "0"; r.dispatchEvent(new w.Event("input"));
    console.log("dial at 0:", txt("#dialVal"), "|", txt("#dLet"), "|", txt("#dPer"), "|", txt("#dGood"));
    click($("#dialFz")); console.log("dial back to Takt's lines:", txt("#dialVal"), "|", txt("#dLet"), "| pressed:", $("#dialFz").getAttribute("aria-pressed"));
  }
}
