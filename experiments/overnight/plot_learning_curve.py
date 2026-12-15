# plot_learning_curve.py — chart + sensitivity fit for experiments/learning_curve.md. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d = json.load(open("experiments/evidence/learning_curve/learning_curve.json")); col = dict(zip(d, ["#2563eb", "#dc2626", "#15803d", "#9333ea", "#f59e0b"]))
sens = {}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
for c, v in d.items():
    pts = [p for p in v["points"] if "catch" in p]; n = np.array([p["n"] for p in pts]); y = np.array([p["catch"] for p in pts]); ok = np.array([p["fa"] <= 0.06 for p in pts])
    lo = y - np.array([p["catch_ci"][0] for p in pts]); hi = np.array([p["catch_ci"][1] for p in pts]) - y
    a1.errorbar(n, y, yerr=[lo, hi], fmt="none", ecolor=col[c], alpha=.5, capsize=2)
    a1.plot(n[ok], y[ok], "o-", color=col[c], label=f"{c} (p={v['p_real']:.2f})"); a1.plot(n[~ok], y[~ok], "o", mfc="none", color=col[c])
    if ok.sum() >= 2:   # sensitivity: catch vs log2(n) on in-budget points only; beyond the data = projection
        k, b = np.polyfit(np.log2(n[ok]), y[ok], 1); nmax = n[ok].max(); x = np.array([nmax, 1000]); yy = np.clip(k * np.log2(x) + b, 0, 1)
        if nmax < 1000: a1.plot(x, yy, "--", color=col[c], alpha=.6)
        sens[c] = dict(per_doubling=float(k), in_budget_points=n[ok].tolist(), at_1000=float(np.clip(k * np.log2(1000) + b, 0, 1)), projection=bool(nmax < 1000))
    m = np.array([p["missed_per_1000"] for p in pts]); a2.plot(n[ok], m[ok], "o-", color=col[c]); a2.plot(n[~ok], m[~ok], "o", mfc="none", color=col[c])
for a in (a1, a2): a.set_xscale("log"); a.set_xticks([50, 100, 200, 400, 700, 1000]); a.set_xticklabels(["50", "100", "200", "400", "700", "1000"]); a.set_xlabel("training cycles from the cell's own runs")
a1.set_ylabel("held-out failures caught (5% false-alarm cut)"); a1.set_ylim(0, 1); a1.legend(fontsize=7, loc="upper left")
a1.set_title("Catch vs cycles (hollow = over 6% false alarms; dashed = projection)", fontsize=9)
a2.set_ylabel("missed failures per 1,000 cycles (real failure rate)"); a2.set_title("Missed failures per 1,000 cycles (filled = within budget)", fontsize=9)
fig.tight_layout(); fig.savefig("experiments/evidence/learning_curve/learning_curve.png", dpi=110)
json.dump(sens, open("experiments/evidence/learning_curve/sensitivity_fit.json", "w"), indent=1); print(json.dumps(sens, indent=1))
