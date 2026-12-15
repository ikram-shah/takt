# gates.py — FROZEN keep gates (v2 2026-12-07: gate 5 also requires the group-level permuted-label test; gate 6 adds the adjacent-group label test; v3: gate 5 uses 50-shuffle nulls, group null needs >= 20 groups, gate 6 two-sided). The SHA-256 of this file is written into every report; change it only between batches,
# with a DECISIONS.md line. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
FA_MAX = 0.01            # gate 1: false alarms under 1% (point estimate, validation, 1% point)
MIN_TYPE_N = 50          # gates 2/3: a type decides only with >= 50 failures (in that split)
SHUF_AUC_MAX = 0.60      # gate 5: shuffled-label AUC
SHUF_CATCH_LO_MAX = 0.02 # gate 5: Wilson lower bound of shuffled-label catch at the 1% point
ADJ_AUC_MAX = 0.70      # gate 6 (v2): neighbouring groups' failure rate must not predict the label (sessions spanning groups)
ADJ_AUC_MIN = 0.30      # gate 6 (v3): two-sided — a split cut exactly at outcome changes scores ~0.1 and cannot detect anything
MIN_GROUPS_FOR_GROUP_NULL = 20   # gate 5 (v3): below this the group-level null is not decidable -> held, not passed
NULL_AUC_MEAN_MAX = 0.55         # gate 5 (v3): mean AUC over 50 shuffled-label runs
NULL_EXCESS_MAX = 0.02           # gate 5 (v3): mean (shuffled catch - shuffled false alarms) at the 1% point
TOO_GOOD = dict(val_minus_search=0.10, real_catch=0.97, shuf_auc=0.55, type_full_n=50)

def evaluate(c, inc, shuf, hygiene, tags, real=True):
    """c / inc: dicts with 'val' and 'search' count dicts at the 1% point (from core.counts); inc may be None (first batch:
    the batch baseline stands in). shuf: dict(auc, caught, n_fail, catch_ci). hygiene: dict of bools. tags: feature-block tags."""
    g = {}
    v, s = c["val"], c["search"]
    g["1_false_alarms_under_1pct"] = (v["flagged"] / max(v["n_good"], 1) < FA_MAX, f"{v['flagged']}/{v['n_good']} flagged, Wilson {v['fa_ci']}")
    drops = []
    if inc is not None:
        for split in ("val", "search"):
            for t, (k, n) in c[split]["by_type"].items():
                if n >= MIN_TYPE_N and t in inc[split]["by_type"] and k < inc[split]["by_type"][t][0]: drops.append(f"{split}:{t} {inc[split]['by_type'][t][0]}->{k}/{n}")
    g["2_no_type_with_50plus_failures_drops"] = (not drops, "; ".join(drops) or "none (types with >= 50 failures, validation and search)")
    small = sorted({t for split in ("val", "search") for t, (k, n) in c[split]["by_type"].items() if n < MIN_TYPE_N})
    g["3_small_types_not_decided"] = (True, f"reported only: {small}" if small else "no small types")
    g["4_wilson_cis_present"] = (all(x is not None for x in v["catch_ci"] + v["fa_ci"]), f"catch {v['catch_ci']}, fa {v['fa_ci']}")
    def nul(t):
        if t is None: return False, "null not run"
        if t.get("not_decidable"): return False, f"group null NOT DECIDABLE ({t['n_groups']} groups < {MIN_GROUPS_FOR_GROUP_NULL}): held"
        ok = t["auc_mean"] < NULL_AUC_MEAN_MAX and t["catch_minus_fa_mean"] <= NULL_EXCESS_MAX
        return ok, (f"{t['kind']} null (n={t['n']}): AUC {t['auc_mean']}±{t['auc_sd']} (within-fold {t['auc_within_mean']}), "
                    f"catch-FA {t['catch_minus_fa_mean']}, real AUC p={t['p_real']}")
    if "null_row" in shuf and shuf["null_row"] is not None:          # v3: 50-shuffle nulls (row, and group when >= 20 groups)
        a, da = nul(shuf["null_row"]); b, db = nul(shuf.get("null_group")); g["5_shuffled_label_leak_test"] = (a and b, da + " | " + db)
    else:                                                               # v1/v2 records (single shuffle) kept readable
        ok1 = lambda t: t is not None and t["auc"] is not None and t["auc"] < SHUF_AUC_MAX and t["catch_ci"][0] <= SHUF_CATCH_LO_MAX
        g["5_shuffled_label_leak_test"] = (ok1(shuf) and (shuf.get("group") is None or ok1(shuf.get("group"))), f"single-shuffle (v1/v2) AUC {shuf['auc']}")
    g["6_split_hygiene"] = (all(v_ for k_, v_ in hygiene.items() if isinstance(v_, bool)), str(hygiene))
    lk = True; det = "n/a (no operator retries in this dataset)"
    if "not_retried" in v:
        lk = not tags.get("reads_after_step") and (inc is None or v["not_retried"][0] >= inc["val"]["not_retried"][0])
        det = f"not-retried failures caught {v['not_retried'][0]}/{v['not_retried'][1]}" + (f" (incumbent {inc['val']['not_retried'][0]})" if inc else "") + (" | reads after the step: never keepable" if tags.get("reads_after_step") else "")
    elif tags.get("reads_after_step"): lk, det = False, "reads after the step: never keepable"
    g["7_operator_retry_leak_control"] = (lk, det)
    g["8_beats_incumbent"] = (inc is None or v["caught"] > inc["val"]["caught"], f"{v['caught']} vs incumbent {inc['val']['caught'] if inc else 'none'}")
    flagsTG = []
    if v["caught"] / max(v["n_fail"], 1) - s["caught"] / max(s["n_fail"], 1) > TOO_GOOD["val_minus_search"]: flagsTG.append("validation catch > search catch + 10 points")
    if real and v["caught"] / max(v["n_fail"], 1) >= TOO_GOOD["real_catch"]: flagsTG.append("real-data catch >= 97%")
    if shuf["auc"] is not None and shuf["auc"] >= TOO_GOOD["shuf_auc"]: flagsTG.append("shuffled AUC >= 0.55")
    if real and any(n >= TOO_GOOD["type_full_n"] and k == n for t, (k, n) in v["by_type"].items()): flagsTG.append("a type with >= 50 failures at 100%")
    return dict(gates={k: dict(pass_=bool(p), detail=d) for k, (p, d) in g.items()}, all_pass=all(p for p, _ in g.values()), too_good=flagsTG)
