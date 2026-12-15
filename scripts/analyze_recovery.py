# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Aggregate runs/rec_<task>/episodes.jsonl into the step-4 numbers (markdown + json)."""
import json
import sys
import math
from collections import Counter, defaultdict
from pathlib import Path


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (100 * max(0, c - h), 100 * min(1, c + h))


def pct(k, n):
    if n == 0:
        return "n/a (0)"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100*k/n:.1f}% [{lo:.0f}-{hi:.0f}]"


SUFFIX = sys.argv[1] if len(sys.argv) > 1 else ""


def load(task):
    p = Path(f"runs/rec_{task}{SUFFIX}/episodes.jsonl")
    return [json.loads(line) for line in open(p)] if p.exists() else []


def analyze(eps):
    seg_att, seg_fail = Counter(), Counter()
    fails = []
    for e in eps:
        for s in e["segments"]:
            seg_att[s["segment"]] += 1
            if not s["try1"]["ok"]:
                seg_fail[s["segment"]] += 1
                fails.append(s)
    return seg_att, seg_fail, fails


def block(fails, label):
    n = len(fails)
    rec = sum(f["try2"]["ok"] for f in fails)
    same = sum(f["same_mode"] for f in fails)
    t2fail = n - rec
    ctrl = sum(f["control"]["ok"] for f in fails)
    both = sum(f["try2"]["ok"] and f["control"]["ok"] for f in fails)
    ronly = sum(f["try2"]["ok"] and not f["control"]["ok"] for f in fails)
    conly = sum(f["control"]["ok"] and not f["try2"]["ok"] for f in fails)
    held = sum(f.get("precondition_held_after_move", True) for f in fails)
    return {
        "label": label, "n_failed_segments": n,
        "rollback_to": dict(Counter(f.get("rollback_to", f["segment"]) for f in fails)),
        "recovery": pct(rec, n), "control_no_moveback": pct(ctrl, n),
        "paired": {"both": both, "recovery_only": ronly, "control_only": conly, "neither": n - both - ronly - conly},
        "second_try_same_failure_of_all": pct(same, n), "second_try_same_failure_of_retry_failures": pct(same, t2fail),
        "precondition_held_after_move": pct(held, n),
        "recovery_given_precondition_held": pct(sum(f["try2"]["ok"] for f in fails if f.get("precondition_held_after_move", True)), held),
    }


def main():
    out = {}
    md = []
    all_fails = []
    for task in ("insertion", "transfer_cube"):
        eps = load(task)
        if not eps:
            continue
        att, fl, fails = analyze(eps)
        all_fails += [dict(f, task=task) for f in fails]
        t = {"episodes": len(eps), "segments": {}, "outcomes": Counter(e["outcome"] for e in eps)}
        first_try_complete = sum(all(s["try1"]["ok"] for s in e["segments"]) and e["outcome"] == "task_success" for e in eps)
        t["task_success_first_try_only"] = pct(first_try_complete, len(eps))
        t["task_success_with_one_retry_per_segment"] = pct(sum(e["outcome"] == "task_success" for e in eps), len(eps))
        t["env_success_within_400_steps"] = pct(sum(e["env_success_within_400"] for e in eps), len(eps))
        t["mean_total_steps"] = sum(e["total_steps"] for e in eps) / len(eps)
        t["mean_wall_s_per_episode"] = sum(e["wall_s"] for e in eps) / len(eps)
        for seg in att:
            sf = [f for f in fails if f["segment"] == seg]
            t["segments"][seg] = {"first_try_failure_rate": pct(fl[seg], att[seg]),
                                  "modes_try1": dict(Counter(f["try1"]["mode"] for f in sf)),
                                  "modes_try2_failures": dict(Counter(f["try2"]["mode"] for f in sf if not f["try2"]["ok"])),
                                  **block(sf, f"{task}/{seg}")}
        t["all"] = block(fails, f"{task}/all")
        t["noise"] = block([f for f in fails if f["noise"]], f"{task}/noise")
        t["no_noise"] = block([f for f in fails if not f["noise"]], f"{task}/no_noise")
        out[task] = t
    out["combined"] = block(all_fails, "combined")
    out["combined_noise"] = block([f for f in all_fails if f["noise"]], "combined/noise")
    out["combined_no_noise"] = block([f for f in all_fails if not f["noise"]], "combined/no_noise")
    json.dump(out, open(f"runs/recovery_summary{SUFFIX}.json", "w"), indent=2, default=dict)

    def row(b):
        p = b["paired"]
        return (f"| {b['label']} | {b['n_failed_segments']} | {b['recovery']} | {b['control_no_moveback']} | "
                f"{p['recovery_only']}/{p['control_only']}/{p['both']}/{p['neither']} | "
                f"{b['second_try_same_failure_of_all']} | {b['precondition_held_after_move']} |")
    md.append("| group | failed segs | recovery (try 2 ok) | control: keep running, no move-back | paired rec-only/ctrl-only/both/neither | 2nd try fails same way (of all failures) | precondition held after move-back |")
    md.append("|---|---|---|---|---|---|---|")
    for task in ("insertion", "transfer_cube"):
        if task in out:
            for seg, s in out[task]["segments"].items():
                md.append(row(s))
            md.append(row(out[task]["all"]))
            md.append(row(out[task]["noise"]))
            md.append(row(out[task]["no_noise"]))
    md += [row(out["combined"]), row(out["combined_noise"]), row(out["combined_no_noise"])]
    Path(f"runs/recovery_table{SUFFIX}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    for task in ("insertion", "transfer_cube"):
        if task in out:
            t = out[task]
            print(f"\n## {task}: episodes {t['episodes']} outcomes {dict(t['outcomes'])}")
            for k in ("task_success_first_try_only", "task_success_with_one_retry_per_segment",
                      "env_success_within_400_steps", "mean_total_steps", "mean_wall_s_per_episode"):
                print(f"- {k}: {t[k]}")
            for seg, s in t["segments"].items():
                print(f"- {seg}: first-try failure {s['first_try_failure_rate']}; modes try1 {s['modes_try1']}; "
                      f"try2 failure modes {s['modes_try2_failures']}; 2nd-try-same of retry failures "
                      f"{s['second_try_same_failure_of_retry_failures']}; recovery given precondition held "
                      f"{s['recovery_given_precondition_held']}")


if __name__ == "__main__":
    main()
