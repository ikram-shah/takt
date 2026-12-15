# report.py — per-batch report.md from report.json (counts first, Wilson CIs, gates, escapes, miss triage, provenance).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, sys

def _c(d): return f"{d['caught']}/{d['n_fail']} caught {d['catch_ci']} · {d['flagged']}/{d['n_good']} flagged {d['fa_ci']}"
def _cfg(c): return f"{'+'.join(c['features'])} · {c['model']} · {c['cut']}"
def _types(d): return ", ".join(f"{t} {k}/{n}" for t, (k, n) in d["by_type"].items())
def _esc(e):
    s = f"{e['per_1000_lo']}–{e['per_1000_hi']} per 1,000 ({e['escapes_lo']}–{e['escapes_hi']} of {e.get('steps', e.get('cycles'))}); no checker {e['no_checker_per_1000']}"
    return s + (f"; recovered {e['recovered']}, held {e['held']}, flagged with no observed retry {e['no_retry']}" if "recovered" in e else "")

def write(name):
    R = json.load(open(f"experiments/system/reports/{name}/report.json")); L = []
    sim = any(k.startswith("sim") for k in R["datasets"])
    L += [f"# Batch {name}" + (" — includes SIMULATION" if sim else ""), "",
          f"gates.py sha256 `{R['gates_sha']}` · git `{R['git'][0][:10]}`{' (experiments/system dirty)' if R['git'][1] else ''} · {R['minutes']} min · {R['t']}", "",
          "Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), "
          "with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out "
          "from this system but earlier project rounds saw those recordings.", ""]
    for ds, D in R["datasets"].items():
        lab = "SIMULATION — " if ds.startswith("sim") else ""
        L += [f"## {lab}{ds}", "", f"data sha `{D['data_sha'][:16]}` · split sha `{D['split_sha'][:16]}` · {D['n_configs']} configs · validation looks {D['looks_used']}/{D['looks_allowed']} (+ incumbent)", ""]
        I = D["incumbent"]
        L += [f"**Incumbent** ({'batch baseline' if I['is_batch_baseline'] else 'judge-approved'}) `{I['config_sha']}` {_cfg(I['config'])}", "",
              f"- search: {_c(I['search']['1%'])}", f"- validation: {_c(I['val']['1%'])}", f"- validation types: {_types(I['val']['1%'])}",
              f"- escapes (validation, 1% point): {_esc(I['escapes']['1%'])}", ""]
        L += ["| rank | config | sha | search 1% point | AUC | tags |", "|---|---|---|---|---|---|"]
        for i, t in enumerate(D["top_search"]): L.append(f"| {i + 1} | {_cfg(t['config'])} | `{t['config_sha']}` | {_c(t['1%'])} | {t['auc']} | {','.join(t['tags']) or '-'} |")
        L.append("")
        for v in D["validated"]:
            g = v["gates"]
            L += [f"### Validated `{v['config_sha']}` {_cfg(v['config'])} — {'ALL GATES PASS' if g['all_pass'] else 'FAILS GATES'}", "",
                  f"- validation 1%: {_c(v['val']['1%'])}; 5%: {_c(v['val']['5%'])}; AUC {v['auc_val']}",
                  f"- validation types: {_types(v['val']['1%'])}" + (f"; not-retried failures {v['val']['1%']['not_retried'][0]}/{v['val']['1%']['not_retried'][1]}" if "not_retried" in v["val"]["1%"] else ""),
                  f"- escapes after retry + second check (validation, 1% point): {_esc(v['escapes']['1%'])}",
                  f"- shuffled labels: AUC {v['shuffled']['auc']}, caught {v['shuffled']['caught']}/{v['shuffled']['n_fail']} {v['shuffled']['catch_ci']}",
                  f"- too-good flags: {', '.join(g['too_good']) or 'none'}", "", "| gate | pass | detail |", "|---|---|---|"]
            L += [f"| {k} | {'PASS' if x['pass_'] else '**FAIL**'} | {x['detail']} |" for k, x in g["gates"].items()]
            L.append("")
        T = D["triage_search"]
        L += [f"**Miss triage (search split, best config, 1% point):** {T['misses']} misses of {T['failures']} failures; "
              f"learnable from recorded signals {T['learnable_from_recorded']}; needs a missing signal {T['needs_missing_signal']}. "
              f"**Ceiling {T['ceiling'][0]}/{T['ceiling'][1]} ({100 * T['ceiling_rate']:.1f}%)**" + (f", at the union's cost of {T['union_flagged_good'][0]}/{T['union_flagged_good'][1]} good flagged" if "union_flagged_good" in T else "") + f" — {T['note']}.", ""]
        L += [f"- {k}: {n}" for k, n in T["by_missing_signal"].items()] + [""]
    open(f"experiments/system/reports/{name}/report.md", "w").write("\n".join(L))

if __name__ == "__main__": write(sys.argv[1])
