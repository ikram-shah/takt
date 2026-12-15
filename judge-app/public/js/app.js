// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import { loadCore, runScenario, runAll } from "./core.js";
import { withoutTakt, compare } from "./baseline.js";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const POSE = { COMMIT: "commit", RECOVER: "recover", HOLD: "hold", REFUSED: "call", DUPLICATE: "call", RELEASED: "idle", ACK: "check" };
const secs = (ms) => (ms == null ? "—" : (ms / 1000).toFixed(1) + " s");   // Takt's record has no timestamps (and no QNX timing is published)
const hex = (b) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
const unhex = (h) => new Uint8Array(h.match(/../g).map((x) => parseInt(x, 16)));
const params = new URLSearchParams(location.search);

function setMascot(img, reply) {
  img.src = `img/mascot-${POSE[reply] ?? "idle"}.svg`;
  img.classList.remove("pop"); void img.offsetWidth; img.classList.add("pop");
}
const SAY = { ACK: "OK, NOTED", DUPLICATE: "IGNORED", RELEASED: "RESTARTED" };
function chip(reply) { return `<span class="chip ${esc(reply)}">${esc(SAY[reply] ?? reply)}</span>`; }
// Plain words for the core's reason codes. The code itself stays in the cell's title for anyone checking against the source.
const WHY = {
  started: "step started", heartbeat: "AI is alive", none: "all fine so far",
  worked: "checker confirmed it", verified: "checker confirmed it", retry_in_budget: "failed, retry left", budget_spent: "failed, no retries left",
  budget: "failed, out of time", deadline: "failed, out of time", watchdog: "AI stopped responding", stale_sensor: "reading too old", stale_evidence: "reading too old",
  no_evidence: "no evidence", unsure: "checker can't tell", duplicate_action: "already decided",
  not_authorised: "only an operator may", operator_release: "operator restarted it", held: "line already stopped",
  unknown_action: "unknown step",
};
const why = (r) => `<span title="${esc(r)}">${esc(WHY[r] ?? r)}</span>`;
// Plain titles, one-liners and descriptions for the nine test cases (the vectors file keeps its own ids and wording).
const CASE = {
  "clean": ["A step that works", "Nothing goes wrong", "The checker sees the part properly in place. Takt lets it move on."],
  "missed-then-ok": ["Misses once, then works", "One retry fixes it", "The robot's grip misses. There's time and a retry left, so Takt sends it back to try again. The second try works."],
  "retry-storm": ["It keeps failing", "Retries run out", "The robot fails, and fails again. Once its two retries are used up, Takt stops the line and calls a person."],
  "out-of-time": ["Out of time", "Fails after its time is up", "The step fails after its time at the station is up. There's no time left to retry, so Takt stops the line."],
  "hung-policy": ["The AI freezes", "AI stops responding", "In the middle of a step, the AI stops sending its regular “I'm alive” signal. Takt notices by itself and stops the line."],
  "stale-sensor": ["An old sensor reading", "Says it worked, reading too old", "The checker says the step worked, but its sensor reading is too old to trust. Takt won't count it."],
  "duplicate-id": ["The same result arrives twice", "Network sends a copy", "A network glitch delivers the same result twice. Takt has already decided that step, so the copy changes nothing."],
  "unsure": ["The checker can't tell", "Score in the grey zone", "The checker's score falls in the grey zone: it can't tell whether the step worked. Takt doesn't guess. It stops and asks a person."],
  "ai-release": ["The AI tries to restart the line", "Only an operator may", "The line is stopped. The AI tries to restart it by itself and is refused. Only the operator can restart it."],
};
const NOTE = {
  "hung-policy": "On QNX, this check is a kernel timer that wakes Takt up, so it works even if the AI is completely frozen.",
  "ai-release": "On QNX, the operating system's security policy checks who is asking. In the browser there's no operating system, so the page tells Takt who is asking.",
  "out-of-time": "On QNX, the kernel timer stops the line a moment before this late result arrives, so Takt turns the late result away instead of answering it. That's the one case of 9 that differs on QNX. The line is stopped either way.",
};
const caseTitle = (s) => CASE[s.id]?.[0] ?? s.title;
const age = (ms) => ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : ms + " ms";
function describe(s) {
  switch (s.call) {
    case "begin": return "The AI starts the step";
    case "result": {
      if (s.outcome === "NO_EVIDENCE") return "Checker: no evidence either way";
      const c = vectors.config, mid = s.score > c.fail_threshold && s.score < c.commit_threshold;
      const what = mid ? "can't tell" : s.outcome === "OK" ? "it worked" : "it failed";
      return `Checker: ${what} (score ${s.score}, reading ${age(s.age)} old)`;
    }
    case "hb": return "The AI says “I'm alive”";
    case "tick": return "Time passes. Takt checks the clock";
    case "release": return s.role === "AI" ? "The AI tries to restart the line" : "The operator restarts the line";
  }
  return s.call;
}
// What just happened, in a sentence, for the caption under the controls.
function sayOn(s, got) {
  const c = vectors.config;
  switch (got.reason) {
    case "started": return "The AI starts the step. Takt starts the clock for this station.";
    case "heartbeat": return "The AI checks in. Takt notes it's still alive.";
    case "worked": case "verified": return "The checker confirmed the step with a fresh reading. Takt lets the part move on.";
    case "retry_in_budget": return "The checker says it failed. There's time and a retry left, so Takt sends the robot to try again at this station.";
    case "budget_spent": return "It failed again and no retries are left. Takt stops the line and calls a person.";
    case "budget": case "deadline": return "The step failed after its time ran out. No time to retry, so Takt stops the line and calls a person.";
    case "watchdog": return `The AI hasn't checked in for over ${c.hb_timeout_ms} ms. Takt doesn't need the AI to act: it stops the line and calls a person.`;
    case "stale_sensor": case "stale_evidence": return `The checker says it worked, but its reading is ${age(s.age ?? 0)} old (the limit is ${c.evidence_max_age_ms} ms). Takt won't count it. It stops and calls a person.`;
    case "no_evidence": return "There's no evidence the step worked. Takt stops the line and calls a person.";
    case "unsure": return `The checker's score is ${s.score}: between ${c.fail_threshold} and ${c.commit_threshold}, so it can't tell. Takt doesn't guess. It stops the line and calls a person.`;
    case "duplicate_action": return "The same result arrived again. Takt already decided this step, so the copy changes nothing.";
    case "not_authorised": return "The AI tried to restart the stopped line itself. Refused: only an operator can.";
    case "operator_release": return "The operator checked the cell and restarted the line. That's the only way it restarts.";
    case "held": return "The line is already stopped, waiting for a person.";
  }
  if (got.reply === "ACK") return s.call === "tick" ? "Takt checks the clock. All fine so far." : "Takt notes it.";
  return `Takt answers ${got.reply}.`;
}

// ---------- operator screen ----------
const PLAIN = {
  watchdog: "The AI stopped responding: no “I'm alive” signal in time.",
  budget: "The step failed after its time at the station ran out.",   // Takt's reason name since 12 Dec
  deadline: "The step failed after its time at the station ran out.",
  budget_spent: "The step failed and every allowed retry is used.",
  no_evidence: "There's no evidence the step worked.",
  stale_sensor: "The sensor reading is too old to trust.",   // Takt's reason name since 12 Dec
  stale_evidence: "The sensor reading is too old to trust.",
  unsure: "The checker can't tell whether the step worked.",
  held: "The line is already stopped.",
};
function renderOp(el, o) {
  if (!o) { el.innerHTML = ""; return; }
  const cfg = vectors.config;
  if (o.released) {
    el.innerHTML = `<div class="op released"><div class="bar"><span>WHAT THE OPERATOR SEES · SIMULATED CELL</span><span>${secs(o.now)}</span></div>` +
      `<div class="body"><h3>Line running again</h3><p class="shows">Restarted by the operator. The AI could not do this itself.</p></div></div>`;
    return;
  }
  const ev = o.lastResult;
  const evText = ev ? (ev.outcome === "NO_EVIDENCE" ? "none" :
    `checker said ${ev.score > vectors.config.fail_threshold && ev.score < vectors.config.commit_threshold ? "it can't tell" : "it " + (ev.outcome === "OK" ? "worked" : "failed")}, score ${ev.score}, reading ${age(ev.age)} old`) : "none yet";
  el.innerHTML = `<div class="op"><div class="bar"><span>WHAT THE OPERATOR SEES · SIMULATED CELL</span><span>${secs(o.now)}</span></div><div class="body">` +
    `<h3>Line stopped. Takt is calling you.</h3><p>${esc(PLAIN[o.reason] ?? o.reason)}</p>` +
    `<dl><dt>EVIDENCE</dt><dd>${esc(evText)}</dd>` +
    `<dt>RETRIES LEFT</dt><dd>${o.retriesLeft} of ${cfg.retry_budget}</dd>` +
    `<dt>WHO CAN RESTART</dt><dd>Only an operator. On QNX, the security policy checks this.</dd></dl>` +
    (o.aiTried ? `<p class="bad">The AI tried to restart the line itself. Refused.</p>` : "") +
    `<p class="shows">Check the cell and the part, then restart when it's safe to go on.</p>` +
    (o.interactive ? `<button class="btn primary" id="opRelease">Restart as the operator</button>` : "") +
    `</div></div>`;
  if (o.interactive) el.querySelector("#opRelease").addEventListener("click", () => ownEvent("relop", "Operator: restart the line"));
}

// ---------- step contract ----------
// One contract for every step in this cell. The rows name the core's own reason codes;
// a row lights up when the core's reply carries that reason.
function contractRows(c) {
  return [
    ["no_evidence", "The checker has no evidence", "HOLD"],
    ["stale_sensor", `The evidence is older than ${c.evidence_max_age_ms} ms`, "HOLD"],
    ["worked", `It worked, with a score of ${c.commit_threshold} or more`, "COMMIT"],
    ["unsure", `The score is between ${c.fail_threshold} and ${c.commit_threshold}: can't tell`, "HOLD"],
    ["budget", "It failed and the step's time in the beat is up", "HOLD"],
    ["budget_spent", `It failed and all ${c.retry_budget} retries are used`, "HOLD"],
    ["retry_in_budget", "It failed, with time and retries left", "RECOVER"],
    ["watchdog", `The AI sends no heartbeat for ${c.hb_timeout_ms} ms`, "HOLD"],
  ];
}
function renderContract() {
  const el = $("#contract"); if (!el) return;
  if (!takt) { el.innerHTML = ""; return; }
  const c = vectors.config;
  el.innerHTML = `<details class="contract"><summary>Takt's full rule list</summary>` +
    `<p>The cell's checker reads the evidence for the step (a gripper, a fixture sensor, a camera) and reports: it worked, it failed, or there's no evidence. Takt applies the same rules to every step. The row that matches the latest step is highlighted.</p>` +
    `<table class="t"><thead><tr><th>If</th><th>Takt answers</th></tr></thead><tbody>` +
    contractRows(c).map(([r, t, d]) => `<tr data-r="${r}"><td>${esc(t)}</td><td>${chip(d)}</td></tr>`).join("") +
    `</tbody></table>` +
    `<p>A failed step is retried at its own station while there's time left, so the part only moves on once the step is confirmed. When the evidence isn't clear, Takt stops for a person instead of passing it. Only the operator can restart the line.</p>` +
    `<p class="foot">Times and thresholds are this demo cell's settings, not measurements.</p></details>`;
}
function markContract(reason) {
  document.querySelectorAll("#contract tr[data-r]").forEach((tr) => tr.classList.toggle("hit", tr.dataset.r === reason));
}

// ---------- tabs ----------
document.querySelectorAll("nav.tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav.tabs button").forEach((x) => x.setAttribute("aria-selected", x === b));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("on", p.id === "p-" + b.dataset.tab));
}));

// ---------- load core + vectors ----------
let core = null, own = null, vectors = null;
async function boot() {
  vectors = await (await fetch("vectors/scenarios.json")).json();
  let build = null;
  try {
    const r = await fetch("core/takt_core.wasm");
    if (!r.ok) throw new Error("not built");
    const bytes = new Uint8Array(await r.arrayBuffer());
    core = await loadCore(bytes); own = await loadCore(bytes);
    const sha = hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
    try { build = await (await fetch("core/BUILD.json")).json(); } catch {}
    $("#coreFoot").textContent = `Decisions on this page come from core/takt_core.wasm (sha256 ${sha.slice(0, 16)}…)` +
      (build ? `, built from ${build.sources.join(", ")} at commit ${build.commit}. Same files takt-mgr runs on QNX.` : ".");
  } catch (e) {
    if (params.get("testcore") === "1") {
      const tb = new Uint8Array(await (await fetch("core/testcore.wasm")).arrayBuffer());
      core = await loadCore(tb); own = await loadCore(tb);
      $("#coreBanner").innerHTML = `<div class="banner warn">Preview only. Decisions here come from a stand-in written to check this page, not from Takt's code. The real core replaces it before release.</div>`;
    } else {
      $("#coreBanner").innerHTML = `<div class="banner info">Takt's decision code hasn't loaded, so the test cases can't run. The record check (option 3) still works.</div>`;
    }
  }
  try { claims = await (await fetch("claims.json")).json(); } catch {}
  renderList();
  $("#play").disabled = false; $("#stepBtn").disabled = false;
  if (core) ownReset();
  else document.querySelectorAll("#p-own button, #runAll").forEach((b) => (b.disabled = true));
  loadRuns();
  loadDial();
}

// ---------- threshold dial (validation split only; hidden unless the file is present and well formed) ----------
// Expects runs/threshold_sweep_validation.json:
// { "split":"validation", "held_out":false, "steps":N, "good":G, "failures":F, "source":"...",
//   "frozen":{"commit":<number or label>,"fail":<number or label>},
//   "points":[{"commit":<number, or the frozen label>,"fail":<number or label>,"frozen":<optional true>,
//              "let_through":n,"to_person":n,"good_committed":n}, ...] }
// The frozen row is the one with frozen:true, or whose commit equals frozen.commit. Exactly one, or the dial stays hidden.
async function loadDial() {
  let d;
  try { const r = await fetch("runs/threshold_sweep_validation.json"); if (!r.ok) return; d = await r.json(); } catch { return; }
  const int = (x) => Number.isInteger(x) && x >= 0;
  const num = (x) => typeof x === "number" && x >= 0 && x <= 1;
  const lab = (x) => typeof x === "string" && x.trim().length > 0 && x.length <= 60;
  const pts = Array.isArray(d?.points) ? d.points : [];
  if (d?.split !== "validation" || d.held_out !== false || !int(d.steps) || !int(d.good) || !int(d.failures) ||
      d.good + d.failures !== d.steps || !d.frozen || !(num(d.frozen.commit) || lab(d.frozen.commit))) return;
  const isFrozen = (p) => p.frozen === true || p.commit === d.frozen.commit;
  const frozenRows = pts.filter(isFrozen);
  if (frozenRows.length !== 1) return;
  const ok = (p) => int(p.let_through) && int(p.to_person) && int(p.good_committed) &&
    p.let_through <= d.failures && p.good_committed <= d.good && p.to_person <= d.steps &&
    (num(p.fail) || lab(p.fail)) && (isFrozen(p) ? (num(p.commit) || lab(p.commit)) : num(p.commit));
  if (!pts.every(ok)) return;
  const fz = frozenRows[0];
  const line = pts.filter((p) => !isFrozen(p)).sort((x, y) => x.commit - y.commit);
  if (!line.length || new Set(line.map((p) => p.commit)).size !== line.length) return;
  const per = (n) => (1000 * n / d.steps).toFixed(1);
  const fzName = num(fz.commit) ? `the lines Takt uses (commit at ${fz.commit.toFixed(2)})` : "the lines Takt uses, set separately for each dataset";
  const el = $("#dial");
  el.innerHTML = `<details class="contract dialbox"><summary>Move the commit line (real recordings, validation split)</summary>
    <p class="shows">Validation split: ${d.steps.toLocaleString("en-US")} real recorded steps. These were used to choose Takt's lines, so this is not a held-out result.</p>
    <p><button class="btn" id="dialFz" aria-pressed="true">Show the lines Takt uses</button></p>
    <label for="dialIn">Or try one commit line for every dataset: <b id="dialVal"></b></label>
    <input type="range" id="dialIn" min="0" max="${line.length - 1}" step="1" value="0">
    <table class="t"><tbody>
      <tr><td>Failures let through as good</td><td id="dLet"></td></tr>
      <tr><td>Steps sent to a person</td><td id="dPer"></td></tr>
      <tr><td>Good steps committed</td><td id="dGood"></td></tr>
    </tbody></table>
    <p class="foot" id="dialFoot"></p></details>`;
  const show = (p, label, frozen) => {
    $("#dialVal").textContent = label;
    $("#dialFz").setAttribute("aria-pressed", String(frozen));
    $("#dLet").textContent = `${p.let_through} of ${d.failures} (${per(p.let_through)} per 1,000 steps)`;
    $("#dPer").textContent = `${p.to_person} of ${d.steps} (${per(p.to_person)} per 1,000 steps)`;
    $("#dGood").textContent = `${p.good_committed} of ${d.good}`;
  };
  const showLine = (i) => { const p = line[i]; show(p, p.commit.toFixed(2) + (lab(p.fail) ? "" : `, retry at ${p.fail.toFixed(2)} or below`), false); };
  $("#dialFoot").textContent = "Lower the line and more steps pass without a person, but more failures get through. " + (d.source ? `Source: ${d.source}.` : "");
  $("#dialIn").addEventListener("input", (e) => showLine(+e.target.value));
  $("#dialFz").addEventListener("click", () => show(fz, fzName, true));
  show(fz, fzName, true);
  el.hidden = false;
}

// ---------- 1: scenarios ----------
let current = null, cursor = 0, timer = null, takt = true, offRows = [], op = null, lastBegun = null;
function setMode(on, id) {
  takt = on;
  $("#tOn").setAttribute("aria-pressed", on); $("#tOff").setAttribute("aria-pressed", !on);
  $("#hDec").textContent = on ? "Takt's answer" : "What the cell did";
  $("#hWhy").textContent = on ? "Why" : "Is that OK?";
  $("#hExp").textContent = on ? "Right answer?" : "";
  $("#offNote").innerHTML = on ? "" : `<div class="banner warn">Takt is off. This is a normal cell that believes the AI's “done”. We modelled it in JavaScript for this page; it is not Takt's code.</div>`;
  const target = id ?? current?.id;
  if (target) pick(target);
  $("#startHint").innerHTML = "";
  guide();
}
$("#tOn").addEventListener("click", () => setMode(true));
$("#tOff").addEventListener("click", () => setMode(false));
let claims = null;
function renderList() {
  $("#scenarioList").innerHTML = vectors.scenarios.map((s) =>
    `<button data-id="${esc(s.id)}" aria-pressed="false"><span class="num">${vectors.scenarios.indexOf(s) + 1}</span> ${esc(caseTitle(s))}<small>${esc(CASE[s.id]?.[1] ?? "")}</small></button>`).join("");
  $("#scenarioList").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => pick(b.dataset.id)));
  // open on the stale-sensor case with Takt off, so the first run shows the problem (gap audit E)
  const first = vectors.scenarios.find((s) => s.id === "stale-sensor") ?? vectors.scenarios[0];
  if (first.id === "stale-sensor") setMode(false, first.id); else pick(first.id);
}
function pick(id) {
  clearInterval(timer);
  current = vectors.scenarios.find((s) => s.id === id); cursor = 0;
  $("#scenarioList").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === id));
  $("#scTitle").textContent = caseTitle(current);
  $("#scShows").textContent = CASE[current.id]?.[2] ?? current.shows;
  const qn = NOTE[current.id] ?? current.qnx_note;
  $("#scNote").innerHTML = qn ? `<div class="note">${esc(qn)}</div>` : "";
  caption(takt ? "Takt is on. Press Play to watch it decide, one step at a time." : "Takt is off. Press Play to see what a normal cell does with this step.", "", "Ready");
  $("#scTable tbody").innerHTML = "";
  setMascot($("#stageMascot"), "ACK");
  offRows = withoutTakt(current, vectors.config);
  op = null; renderOp($("#opTry"), null);
  renderContract();
  if (core) {
    const c = compare(runScenario(core, vectors.config, current), offRows, vectors.config);
    lastCmp = c;
    $("#cmp").innerHTML = `<div class="cmp"><div class="off">Without Takt (a model of a normal cell)<b>${c.off}</b>problem${c.off === 1 ? "" : "s"} got through</div>` +
      `<div class="on">With Takt<b>${c.on}</b>problem${c.on === 1 ? "" : "s"} got through</div></div>`;
    $("#cmp").hidden = true;
    core.reset(vectors.config);
  }
}
const OFFCHIP = { ok: ["ok-off", "MOVED ON"], unproven: ["unproven", "MOVED ON"], bad: ["bad-off", "PROBLEM"] };
const OFFOK = { ok: ["ok", "fine"], unproven: ["bad", "problem: unchecked"], bad: ["bad", "problem"] };
function stepOnce() {
  if (!current || (takt && !core)) return false;
  if (cursor >= current.steps.length) { pick(current.id); }
  if (!takt) {
    const r = offRows[cursor++], k = OFFCHIP[r.g];
    $("#scTable tbody").insertAdjacentHTML("beforeend",
      `<tr class="new"><td class="mono">${secs(r.step.t)}</td><td>${esc(describe(r.step))}</td><td><span class="chip ${k[0]}">${k[1]}</span> ${esc(r.text)}</td><td class="${OFFOK[r.g][0]}">${OFFOK[r.g][1]}</td><td></td></tr>`);
    setMascot($("#stageMascot"), "idle");
    caption(r.g === "ok" ? `${r.text}.` : `${r.text}. That's a problem that got through.`, r.g === "ok" ? "" : "bad", r.g === "ok" ? "Without Takt" : "Without Takt: problem");
    const more = cursor < current.steps.length;
    if (!more) finished(false);
    return more;
  }
  const s = current.steps[cursor++];
  const got = core.call(s);
  const pass = got.reply === s.expect && (!s.why || got.reason === s.why);
  $("#scTable tbody").insertAdjacentHTML("beforeend",
    `<tr class="new"><td class="mono">${secs(s.t)}</td><td>${esc(describe(s))}</td><td>${chip(got.reply)}</td>` +
    `<td>${why(got.reason)}</td><td class="${pass ? "ok" : "bad"}">${pass ? "✓ yes" : "✗ expected " + esc(s.expect)}</td></tr>`);
  caption(sayOn(s, got), { COMMIT: "good", RECOVER: "", HOLD: "hold", REFUSED: "hold", DUPLICATE: "" }[got.reply] ?? "", "Takt says " + (SAY[got.reply] ?? got.reply));
  setMascot($("#stageMascot"), got.reply);
  markContract(got.reason);
  if (s.call === "result") op = op ? { ...op, lastResult: s } : null;
  if (s.call === "begin") lastBegun = s.action;
  if (got.reply === "HOLD") op = { now: s.t, reason: got.reason, action: s.action ?? lastBegun, retriesLeft: got.retriesLeft,
    lastResult: s.call === "result" ? s : (op?.lastResult ?? lastOf(current, cursor)), interactive: false };
  else if (got.reply === "REFUSED" && op) op = { ...op, aiTried: true };
  else if (got.reply === "RELEASED") op = { now: s.t, released: true };
  renderOp($("#opTry"), op);
  const more = cursor < current.steps.length;
  if (!more) finished(true);
  return more;
}
// ---------- the guide and the caption ----------
let lastCmp = null, playedOff = false, playedOn = false;
function caption(text, tone, label) {
  const el = $("#caption"); if (!el) return;
  el.className = "caption" + (tone ? " " + tone : "");
  el.innerHTML = `<span class="cl">${esc(label ?? "What just happened")}</span>${esc(text)}`;
}
function finished(on) {
  if (on) playedOn = true; else playedOff = true;
  const c = lastCmp ?? { off: 0, on: 0 };
  if ($("#cmp")) $("#cmp").hidden = false;
  const n = (k) => `${k} problem${k === 1 ? "" : "s"}`;
  if (on) caption(`With Takt, ${n(c.on)} got through. Without Takt, the same test case let ${n(c.off)} through.` + (playedOff ? " Try another test case from the list, or option 2 to play the robot yourself." : " Switch Takt off and press Play to compare."), c.on === 0 ? "good" : "bad", "Done");
  else caption(`Without Takt, ${n(c.off)} got through in this test case.` + (c.off ? " Now switch Takt on and press Play again." : " Nothing went wrong here, so there's nothing to catch."), c.off ? "bad" : "", "Done");
  guide();
}
function guide() {
  const g = $("#guide"); if (!g) return;
  const done = { pick: !!current, off: playedOff, on: playedOn };
  let now = null;
  for (const li of g.querySelectorAll("li")) {
    const k = li.dataset.g, d = done[k];
    li.classList.toggle("done", d);
    li.classList.toggle("now", !d && !now);
    if (!d && !now) now = k;
  }
  const nudgePlay = (now === "off" && !takt) || (now === "on" && takt);
  $("#play")?.classList.toggle("nudge", nudgePlay);
  $("#tOn")?.classList.toggle("nudge", now === "on" && !takt);
  $("#tOff")?.classList.toggle("nudge", now === "off" && takt);
}
function lastOf(sc, n) { for (let i = n - 1; i >= 0; i--) if (sc.steps[i].call === "result") return sc.steps[i]; return null; }
$("#stepBtn").addEventListener("click", stepOnce);
$("#play").addEventListener("click", () => {
  pick(current.id);
  timer = setInterval(() => { if (!stepOnce()) clearInterval(timer); }, 900);
});
$("#runAll").addEventListener("click", () => {
  const res = runAll(core, vectors);
  const n = res.filter((r) => r.pass).length;
  $("#allResult").innerHTML = `<p class="${n === res.length ? "ok" : "bad"}">${n} of ${res.length} test cases gave the right answer at every step.</p>` +
    res.filter((r) => !r.pass).map((r) => `<p class="bad">${esc(r.title)}: ` + r.rows.filter((x) => !x.pass).map((x) =>
      `expected ${esc(x.step.expect)}, got ${esc(x.got.reply)} (${esc(x.got.reason)})`).join("; ") + "</p>").join("");
  core.reset(vectors.config); if (current) pick(current.id);
});

// ---------- 2: drive it yourself ----------
let now = 0, nextAction = 1000, lastResult = null, curAction = null;
function ownReset() {
  now = 0; nextAction = 1000; lastResult = null; curAction = null;
  own.reset(vectors.config);
  $("#ownTable tbody").innerHTML = "";
  ownOp = null; renderOp($("#opOwn"), null);
  ownShow({ reply: "ACK", retriesLeft: vectors.config.retry_budget, state: "idle" }, null);
}
function ownShow(got, label) {
  $("#clock").textContent = (now / 1000).toFixed(1);
  $("#retries").textContent = got.retriesLeft;
  $("#lineState").textContent = { held: "stopped" }[got.state] ?? got.state;
  if (label) {
    $("#ownTable tbody").insertAdjacentHTML("afterbegin",
      `<tr class="new"><td class="mono">${secs(now)}</td><td>${esc(label)}</td><td>${chip(got.reply)}</td><td>${why(got.reason)}</td><td class="mono">${got.retriesLeft}</td></tr>`);
    setMascot($("#ownMascot"), got.reply);
  }
}
let ownOp = null;
document.querySelectorAll("#p-own [data-ev]").forEach((b) => b.addEventListener("click", () => ownEvent(b.dataset.ev, b.textContent)));
function ownEvent(ev, label) {
  if (!own) return;
  let s = null;
  now += 100;
  const cfg = vectors.config;
  if (ev === "reset") return ownReset();
  if (ev === "begin") { curAction = nextAction++; s = { call: "begin", t: now, action: curAction, step: 1 }; }
  if (ev === "wait") { now += 900; s = { call: "tick", t: now }; label = "Wait 1 second (Takt checks the clock)"; }
  if (ev === "hb") s = { call: "hb", t: now };
  const res = { ok: ["OK", 0.95, 40], fail: ["FAIL", 0.05, 40], unsure: ["OK", 0.55, 40], noev: ["NO_EVIDENCE", 0, 0], stale: ["OK", 0.95, cfg.evidence_max_age_ms * 8] }[ev];
  if (res) {
    if (curAction === null) curAction = nextAction++;
    s = { call: "result", t: now, action: curAction, outcome: res[0], score: res[1], age: res[2] };
    lastResult = s;
  }
  if (ev === "dup") { if (!lastResult) return; s = { ...lastResult, t: now }; }
  if (ev === "relai") s = { call: "release", t: now, role: "AI" };
  if (ev === "relop") s = { call: "release", t: now, role: "OPERATOR" };
  if (!s) return;
  const got = own.call(s);
  ownShow(got, label);
  if (got.reply === "HOLD") ownOp = { now, reason: got.reason, action: curAction, retriesLeft: got.retriesLeft, lastResult, interactive: true };
  else if (got.reply === "REFUSED" && ownOp) ownOp = { ...ownOp, now, aiTried: true };
  else if (got.reply === "RELEASED") ownOp = { now, released: true };
  else if (got.reply === "ACK" && s.call === "begin") ownOp = null;
  renderOp($("#opOwn"), ownOp);
}

// ---------- 3: replay + verify ----------
let run = null, records = null;
async function link(prev, rec) {
  if (core && core.hasChainLink && run.link === "core") return core.chainLink(prev, rec);
  const buf = new Uint8Array(prev.length + rec.length); buf.set(prev); buf.set(rec, prev.length);
  return new Uint8Array(await crypto.subtle.digest("SHA-256", buf));
}
function plainEvent(ev) {
  const m = /^(\w+)\s+action\s+(\d+)$/.exec(String(ev));
  if (!m) return ev;
  return ({ begin: "step started", result: "checker's result" }[m[1]] ?? m[1]) + ` (step no. ${m[2]})`;
}
async function loadRuns() {
  try {
    const idx = await (await fetch("runs/index.json")).json();
    const pickRun = params.get("run") ?? idx.default;
    run = await (await fetch("runs/" + pickRun)).json();
  } catch {
    $("#runSource").textContent = "The recorded QNX run isn't on this page yet.";
    return;
  }
  records = run.entries.map((e) => unhex(e.record_hex));
  $("#runSource").textContent = run.source;
  $("#chainHow").textContent = run.link === "core"
    ? "Each link is computed by Takt's own chain function, from the same WebAssembly core."
    : "Each link is SHA-256 of the previous link followed by the entry's recorded bytes, computed by your browser.";
  $("#runTable tbody").innerHTML = run.entries.map((e, i) =>
    `<tr id="r${i}"><td class="mono">${e.seq}</td><td class="mono">${secs(e.t_ms)}</td><td>${esc(plainEvent(e.event))}</td><td>${e.decision ? chip(e.decision) : ""}</td><td>${e.reason ? why(e.reason) : ""}</td><td class="mono">${esc(e.hash.slice(0, 12))}…</td></tr>`).join("");
  $("#tamperAt").max = run.entries.length - 1;
  $("#verify").disabled = $("#tamper").disabled = false;
}
async function verify() {
  let prev = unhex(run.genesis);
  document.querySelectorAll("#runTable tr").forEach((r) => r.classList.remove("badrow"));
  for (let i = 0; i < run.entries.length; i++) {
    const h = await link(prev, records[i]);
    if (hex(h) !== run.entries[i].hash) {
      $("#r" + i).classList.add("badrow");
      $("#verifyOut").innerHTML = `<div class="verify broken">The chain breaks at entry ${run.entries[i].seq}. Someone changed the record there, and nothing from that entry on can be trusted.</div>`;
      return;
    }
    prev = h;
  }
  $("#verifyOut").innerHTML = `<div class="verify good">All ${run.entries.length} entries check out: nobody has changed this record. (Last fingerprint ${esc(hex(prev).slice(0, 16))}…)</div>`;
}
$("#verify").addEventListener("click", verify);
$("#tamper").addEventListener("click", () => {
  const k = Math.min(Math.max(0, Math.floor(+$("#tamperAt").value || 0)), run.entries.length - 1);
  records = run.entries.map((e) => unhex(e.record_hex));
  records[k][Math.floor(records[k].length / 2)] ^= 0x01;
  $("#untamper").disabled = false;
  $("#verifyOut").innerHTML = `<div class="verify broken">You changed one byte of entry ${run.entries[k].seq}, in your browser's copy only. Now press Check the record.</div>`;
});
$("#untamper").addEventListener("click", () => {
  records = run.entries.map((e) => unhex(e.record_hex));
  $("#untamper").disabled = true; $("#verifyOut").innerHTML = "";
});

boot();
