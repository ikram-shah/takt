// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// Front page behaviour only. The app itself lives in app.js.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Links, filled in from <body data-repo="..." data-video-link="...">. A link whose URL is empty stays hidden.
const VIDEO_URL = (document.body.dataset.videoLink || "").trim();
const REPO_URL = (document.body.dataset.repo || "").trim();
const fill = (sel, url) => $$(sel).forEach((a) => { a.href = url; a.hidden = false; });
if (/^https:\/\//.test(VIDEO_URL)) fill("a[data-video-link]", VIDEO_URL);
if (/^https:\/\//.test(REPO_URL)) {
  fill("a[data-repo-link]", REPO_URL);
  const c = $("#cloneLine"); if (c) c.textContent = `git clone ${REPO_URL} takt`;
}

// On a phone, open-by-default notes start folded to keep the page short; the summaries stay visible.
if (matchMedia("(max-width: 720px)").matches) $$("details[data-fold-phone]").forEach((d) => { d.open = false; });

// Where am I: the current part of the page, shown in the nav.
const parts = $$(".links a[data-spy]").map((a) => ({ a, el: document.getElementById(a.dataset.spy), name: a.textContent.trim() }));
const bar = $("#progress"), here = $("#here"), nav = $(".nav");
function onScroll() {
  const max = document.documentElement.scrollHeight - innerHeight;
  if (bar) bar.style.width = `${max > 0 ? Math.min(100, (scrollY / max) * 100) : 0}%`;
  const y = scrollY + innerHeight * 0.35;
  let cur = null;
  for (const p of parts) if (p.el && p.el.offsetTop <= y) cur = p;
  for (const p of parts) p.a.classList.toggle("on", p === cur);
  if (here) here.textContent = cur ? cur.name : "";
  if (nav) nav.classList.toggle("scrolled", scrollY > 8);
}
addEventListener("scroll", onScroll, { passive: true });
addEventListener("resize", onScroll);
onScroll();

// Parts of the page fade in as they come into view.
if ("IntersectionObserver" in window && !still) {
  const els = $$(".sec > *, .band .wrap > *");
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  els.forEach((el) => { if (el.getBoundingClientRect().top > innerHeight) { el.classList.add("reveal"); io.observe(el); } });
}

// "See it catch a miss": go to Try it, pick the unsure-checker step, play it without Takt, then with Takt.
const DEMO = "unsure";
let running = false;
async function demo() {
  if (running) return; running = true;
  try {
    $('nav.tabs button[data-tab="try"]')?.click();
    // Land where the action is: the guide on wide screens, the player itself on phones.
    const to = matchMedia("(max-width: 860px)").matches ? $(".stagecard") : $("#guide");
    (to ?? $("#try")).scrollIntoView({ behavior: still ? "auto" : "smooth" });
    const btn = await until(() => $(`#scenarioList button[data-id="${DEMO}"]`) && !$("#play").disabled && $(`#scenarioList button[data-id="${DEMO}"]`));
    if (!btn) return;
    btn.click();
    $("#tOff").click(); $("#play").click();
    const n = await stepsOf(DEMO);
    await until(() => $("#scTable tbody").children.length >= n, 2000 + n * 1200);
    await wait(1400);
    $("#tOn").click(); $("#play").click();
  } finally { running = false; }
}
async function stepsOf(id) {
  try { const v = await (await fetch("vectors/scenarios.json")).json(); return v.scenarios.find((x) => x.id === id).steps.length; }
  catch { return 2; }
}
async function until(fn, ms = 6000) {
  const t0 = performance.now();
  while (performance.now() - t0 < ms) { const v = fn(); if (v) return v; await wait(100); }
  return null;
}
$$("[data-demo]").forEach((b) => b.addEventListener("click", demo));
