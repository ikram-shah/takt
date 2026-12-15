// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// Loads Takt's decision core (WebAssembly) and runs scenario vectors against it.
// Works in the browser and in Node (tests/run-vectors.mjs). No network calls besides
// fetching the .wasm and the vectors file from this site.

export const REPLY = ["COMMIT", "RECOVER", "HOLD", "ACK", "REFUSED", "DUPLICATE", "RELEASED"];
const OUTCOME = { FAIL: 0, OK: 1, NO_EVIDENCE: 2 };
const ROLE = { AI: 0, OPERATOR: 1 };
const REQUIRED = ["takt_wasm_abi", "takt_wasm_reset", "takt_wasm_begin", "takt_wasm_result",
  "takt_wasm_hb", "takt_wasm_tick", "takt_wasm_release", "takt_wasm_reason",
  "takt_wasm_reason_text", "takt_wasm_retries_left", "takt_wasm_state", "memory"];

export async function loadCore(bytes) {
  const { instance } = await WebAssembly.instantiate(bytes, { env: {} });
  const x = instance.exports;
  const missing = REQUIRED.filter((k) => !(k in x));
  if (missing.length) throw new Error("core is missing: " + missing.join(", "));
  if (x.takt_wasm_abi() !== 1) throw new Error("core ABI " + x.takt_wasm_abi() + ", page expects 1");
  const cstr = (p) => {
    const m = new Uint8Array(x.memory.buffer); let e = p;
    while (m[e]) e++;
    return new TextDecoder().decode(m.subarray(p, e));
  };
  return {
    exports: x,
    hasChainLink: "takt_wasm_chain_link" in x && "takt_wasm_buf" in x,
    reset(c) {
      x.takt_wasm_reset(c.retry_budget, c.takt_ms, c.hb_timeout_ms, c.evidence_max_age_ms,
        c.commit_threshold, c.fail_threshold);
    },
    call(s) {
      let r;
      switch (s.call) {
        case "begin": r = x.takt_wasm_begin(s.t, s.action, s.step ?? 1); break;
        case "result": r = x.takt_wasm_result(s.t, s.action, OUTCOME[s.outcome], s.score ?? 0, s.age ?? 0); break;
        case "hb": r = x.takt_wasm_hb(s.t); break;
        case "tick": r = x.takt_wasm_tick(s.t); break;
        case "release": r = x.takt_wasm_release(s.t, ROLE[s.role]); break;
        default: throw new Error("unknown call " + s.call);
      }
      const reasonCode = x.takt_wasm_reason();
      return {
        reply: REPLY[r] ?? "?" + r,
        reason: cstr(x.takt_wasm_reason_text(reasonCode)),
        retriesLeft: x.takt_wasm_retries_left(),
        state: ["idle", "running", "held"][x.takt_wasm_state()] ?? "?",
      };
    },
    // Takt's own chain link, if the core exports it: out = link(prev32, record)
    chainLink(prev32, rec) {
      const p = x.takt_wasm_buf(32 + rec.length + 32);
      const m = new Uint8Array(x.memory.buffer);
      m.set(prev32, p); m.set(rec, p + 32);
      x.takt_wasm_chain_link(p, p + 32, rec.length, p + 32 + rec.length);
      return m.slice(p + 32 + rec.length, p + 64 + rec.length);
    },
  };
}

// Runs one scenario; returns rows with expected vs actual for each step.
export function runScenario(core, config, sc) {
  core.reset(config);
  return sc.steps.map((s) => {
    const got = core.call(s);
    const okReply = got.reply === s.expect;
    const okWhy = !s.why || got.reason === s.why;
    return { step: s, got, pass: okReply && okWhy, okReply, okWhy };
  });
}

export function runAll(core, vectors) {
  return vectors.scenarios.map((sc) => {
    const rows = runScenario(core, vectors.config, sc);
    return { id: sc.id, title: sc.title, pass: rows.every((r) => r.pass), rows };
  });
}
