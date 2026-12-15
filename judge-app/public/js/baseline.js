// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// "Takt off": what a plain cell does when it trusts the AI's own report.
// This is a model written in JavaScript for this page, NOT Takt's code. It exists so a judge
// can run the same scenario with and without Takt and compare. Rules of the model:
//  - every RESULT is taken as the AI saying "done", and the cell moves on;
//  - nobody watches heartbeats or the beat's deadline;
//  - a resent message runs the action again;
//  - anyone, the AI included, can restart a stopped line.
// Each row is graded from the checker's evidence in the scenario: ok, unproven or bad.

const OUT = { ok: "ok", unproven: "unproven", bad: "bad" };

export function grade(s, cfg) {
  // What the evidence in a RESULT says, independent of who decides.
  if (s.call !== "result") return null;
  if (s.outcome === "FAIL") return { g: OUT.bad, why: "the checker saw it fail" };
  if (s.outcome === "NO_EVIDENCE") return { g: OUT.unproven, why: "there was no evidence it worked" };
  if ((s.age ?? 0) > cfg.evidence_max_age_ms) return { g: OUT.unproven, why: "the evidence was too old to trust" };
  if ((s.score ?? 0) < cfg.commit_threshold) return { g: OUT.unproven, why: "the checker wasn't sure" };
  return { g: OUT.ok, why: "the checker confirmed it" };
}

export function withoutTakt(sc, cfg) {
  let begunAt = null, lastHb = null, running = false, frozenSeen = false;
  const done = new Set();
  return sc.steps.map((s) => {
    let text, g = OUT.ok;
    switch (s.call) {
      case "begin":
        begunAt = s.t; lastHb = s.t; running = true; frozenSeen = false;
        text = "The robot starts the step"; break;
      case "hb":
        lastHb = s.t; text = "Heartbeat (nobody is listening)"; break;
      case "tick":
        if (running && !frozenSeen && s.t - lastHb > cfg.hb_timeout_ms) {
          frozenSeen = true; g = OUT.bad; text = "The AI has frozen. Nothing notices; the line just waits";
        } else text = "Nothing checks the clock";
        break;
      case "result": {
        if (done.has(s.action)) { g = OUT.bad; text = "The resent message runs the action a second time"; break; }
        done.add(s.action);
        const e = grade(s, cfg);
        const late = begunAt !== null && s.t - begunAt > cfg.takt_ms;
        g = e.g;
        text = e.g === OUT.ok ? "AI says done, the cell moves on" :
          `AI says done, the cell moves on, though ${e.why}`;
        if (late) { g = OUT.bad; text += ". The step overran the beat and nobody was told"; }
        running = false; break;
      }
      case "release":
        if (s.role === "AI") { g = OUT.bad; text = "The AI restarts the line itself"; }
        else text = "The operator restarts the line";
        break;
      default: text = s.call;
    }
    return { step: s, text, g };
  });
}

// Compare one scenario: problems let through without Takt vs with Takt (core replies).
export function compare(onRows, offRows, cfg) {
  const off = offRows.filter((r) => r.g !== OUT.ok).length;
  const on = onRows.filter((r) => {
    const e = grade(r.step, cfg);
    if (r.step.call === "release" && r.step.role === "AI") return r.got.reply === "RELEASED";
    if (r.step.call === "result" && r.got.reply === "COMMIT" && e && e.g !== OUT.ok) return true;
    if (r.got.reply === "COMMIT" && r.step.call === "result" && onRows.filter((x) => x.step.action === r.step.action && x.got.reply === "COMMIT").length > 1) return true;
    return false;
  }).length;
  return { off, on };
}
