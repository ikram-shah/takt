# runner.py <batch.json> — headless, niced, resumable batch runner (no LLM calls). Search on the search split (5-fold
# GroupKFold, cross-fit cuts), then <= 3 validation looks per dataset (logged), gates, escapes, miss triage, report.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time, itertools
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"): os.environ.setdefault(v, "2")
import numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data, splits, gates
from sklearn.model_selection import GroupKFold

INC = "experiments/system/incumbent.json"
_D = {}
def ds_load(ds):
    if ds not in _D: _D[ds] = data.load(ds)
    return _D[ds]

def X_of(d, feats): return np.hstack([d["blocks"][b] for b in feats]).astype(np.float32)
def tags_of(ds, feats):
    t = {}
    for b in feats: t.update({k: True for k, v in data.block_tags(ds, b).items() if v})
    return t
def cfg_list(batch, ds):
    kind = ds.split(":")[0]; spec = batch["grid"].get(ds) or batch["grid"][kind]
    if "configs" in spec: return spec["configs"]
    return [dict(features=f, model=m, cut=c) for f, m, c in itertools.product(spec["features"], spec["models"], spec["cuts"])]

def run_search(job):
    batch, ds, cfg = job; out = f"runs/system/batches/{batch}/search/{ds.replace(':', '_')}__{core.config_sha(cfg)}"
    if os.path.exists(out + ".json"): return out
    t0 = time.time(); d = ds_load(ds); m = d["split"]["search"]; rows = np.where(m)[0]
    X, y, g, task, ft = X_of(d, cfg["features"])[rows], d["y"][rows], d["group"][rows], d["task"][rows], d["ftype"][rows]
    s, fold = core.oof(X, y, g, cfg["model"]); fl = core.oof_flags(s, fold, y, task, cfg["cut"])
    ret = d["retried"][rows] if "retried" in d else None
    folds_ok = all(not (set(g[fold == i]) & set(g[fold != i])) for i in np.unique(fold))
    res = dict(dataset=ds, config=cfg, config_sha=core.config_sha(cfg), **core.provenance(d), tags=tags_of(ds, cfg["features"]), auc=core.auc(y, s), folds_disjoint=folds_ok,
               search={k: core.counts(fl[k], y, ft, ret) for k in core.TS}, seconds=round(time.time() - t0, 1), t=time.ctime())
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out + ".npz", rows=rows, score=s, fold=fold, f1=fl["1%"], f5=fl["5%"])
    json.dump(res, open(out + ".json", "w"), indent=1, default=str); print("search", ds, cfg, res["search"]["1%"]["caught"], "/", res["search"]["1%"]["n_fail"], "@", res["search"]["1%"]["flagged"], "/", res["search"]["1%"]["n_good"], flush=True)
    return out

def validate(batch, ds, cfg, incumbent=False):
    out = f"runs/system/batches/{batch}/val/{ds.replace(':', '_')}__{core.config_sha(cfg)}"
    if os.path.exists(out + ".json"): return json.load(open(out + ".json"))
    splits.log_look(batch, ds, core.config_sha(cfg), incumbent=incumbent)
    d = ds_load(ds); sr, vr = np.where(d["split"]["search"])[0], np.where(d["split"]["validation"])[0]; X = X_of(d, cfg["features"]); y = d["y"]
    sz = np.load(f"runs/system/batches/{batch}/search/{ds.replace(':', '_')}__{core.config_sha(cfg)}.npz")
    sv = core.model(cfg["model"]).fit(X[sr], y[sr]).score(X[vr]); ret = d["retried"] if "retried" in d else None
    fl = {k: core.flags(sv, d["task"][vr], sz["score"], d["task"][sr], y[sr] == 0, cfg["cut"], t) for k, t in core.TS.items()}
    res = dict(dataset=ds, config=cfg, config_sha=core.config_sha(cfg), **core.provenance(d), incumbent_look=incumbent, auc=core.auc(y[vr], sv),
               val={k: core.counts(fl[k], y[vr], d["ftype"][vr], ret[vr] if ret is not None else None) for k in core.TS},
               escapes={k: core.escapes(d, vr, fl[k]) for k in core.TS})
    # shuffled-label leak test on the search split (same pipeline, permuted labels)
    yp = np.random.default_rng(7).permutation(y[sr]); ss, fo = core.oof(X[sr], yp, d["group"][sr], cfg["model"]); fs = core.oof_flags(ss, fo, yp, d["task"][sr], cfg["cut"])["1%"]
    res["shuffled"] = dict(auc=core.auc(yp, ss), caught=int(fs[yp == 1].sum()), n_fail=int((yp == 1).sum()), catch_ci=core.wilson(int(fs[yp == 1].sum()), int((yp == 1).sum())))
    real_auc = core.auc(y[sr], sz["score"]); NP = max(1, min(4, (os.cpu_count() or 4) - int(os.getloadavg()[0]) - 1))
    res["null_row"] = core.null_stats(X[sr], y[sr], d["group"][sr], d["task"][sr], cfg["model"], cfg["cut"], "row", 50, real_auc, NP)
    res["null_group"] = core.null_stats(X[sr], y[sr], d["group"][sr], d["task"][sr], cfg["model"], cfg["cut"], "group", 50, real_auc, NP) if len(np.unique(d["group"][sr])) >= gates.MIN_GROUPS_FOR_GROUP_NULL else dict(kind="group", not_decidable=True, n_groups=int(len(np.unique(d["group"][sr]))))
    yg = core.group_permuted(y[sr], d["group"][sr]); sg, fg = core.oof(X[sr], yg, d["group"][sr], cfg["model"]); fgs = core.oof_flags(sg, fg, yg, d["task"][sr], cfg["cut"])["1%"]
    res["shuffled_group"] = dict(auc=core.auc(yg, sg), caught=int(fgs[yg == 1].sum()), n_fail=int((yg == 1).sum()), catch_ci=core.wilson(int(fgs[yg == 1].sum()), int((yg == 1).sum())))
    os.makedirs(os.path.dirname(out), exist_ok=True); np.savez_compressed(out + ".npz", rows=vr, score=sv, f1=fl["1%"], f5=fl["5%"])
    json.dump(res, open(out + ".json", "w"), indent=1, default=str); print("val", ds, cfg, res["val"]["1%"]["caught"], "/", res["val"]["1%"]["n_fail"], "@", res["val"]["1%"]["flagged"], "/", res["val"]["1%"]["n_good"], flush=True)
    return res

def main(bpath):
    os.nice(10); B = json.load(open(bpath)); name = B["name"]; t0 = time.time()
    jobs = [(name, ds, c) for ds in B["datasets"] for c in cfg_list(B, ds)]
    nproc = max(1, min(B.get("procs", 3), (os.cpu_count() or 4) - int(os.getloadavg()[0]) - 1))
    print(f"batch {name}: {len(jobs)} search jobs, {nproc} processes", flush=True)
    with ProcessPoolExecutor(nproc) as ex: list(ex.map(run_search, jobs))
    inc_all = json.load(open(INC)) if os.path.exists(INC) else {}; R = dict(batch=name, datasets={})
    for ds in B["datasets"]:
        kind = ds.split(":")[0]; res = [json.load(open(run_search((name, ds, c)) + ".json")) for c in cfg_list(B, ds)]
        d = ds_load(ds); sr = np.where(d["split"]["search"])[0]
        inc_cfg = inc_all.get(ds, {}).get("config") or B["baseline"].get(ds) or B["baseline"][kind]; inc_is_baseline = ds not in inc_all
        if core.config_sha(inc_cfg) not in {r["config_sha"] for r in res}: run_search((name, ds, inc_cfg)); res.append(json.load(open(run_search((name, ds, inc_cfg)) + ".json")))
        inc_sha = core.config_sha(inc_cfg)
        ranked = sorted([r for r in res if not r["tags"].get("reads_after_step") and r["config_sha"] != inc_sha], key=lambda r: -r["search"]["1%"]["caught"])
        inc_v = validate(name, ds, inc_cfg, incumbent=True); inc_s = next(r for r in res if r["config_sha"] == inc_sha)
        inc_pack = dict(val=inc_v["val"]["1%"], search=inc_s["search"]["1%"])
        # union of all configs' out-of-fold 1% flags -> miss triage on the search split
        Z = {r["config_sha"]: np.load(f"runs/system/batches/{name}/search/{ds.replace(':', '_')}__{r['config_sha']}.npz") for r in res}
        robot_valid = [r["config_sha"] for r in res if not r["tags"].get("reads_after_step")]
        union = np.any([Z[k]["f1"] for k in robot_valid], 0); best_s = max(res, key=lambda r: r["search"]["1%"]["caught"] if not r["tags"].get("reads_after_step") else -1)
        tri = core.triage(d, sr, Z[best_s["config_sha"]]["f1"].astype(bool), union)
        sp, _ = splits.masks(data.base(ds), d["group"])
        hyg = dict(search_validation_disjoint=not (set(sp["search"]) & set(sp["validation"])), sealed_not_in_working_cache=not d["split"]["sealed"].any(),
                   cv_folds_disjoint=all(r["folds_disjoint"] for r in res))
        wr = d["split"]["search"] | d["split"]["validation"]; adj = core.adjacency_auc(d["y"][wr], d["group"][wr])
        hyg["adjacent_group_label_auc_within_0.30_0.70"] = bool(adj is None or gates.ADJ_AUC_MIN < adj < gates.ADJ_AUC_MAX); hyg["adjacent_group_label_auc"] = adj
        vals = []
        for r in ranked[:min(B.get("validate_top", 3), splits.MAX_LOOKS)]:
            v = validate(name, ds, r["config"]); cand = dict(val=v["val"]["1%"], search=r["search"]["1%"])
            ge = gates.evaluate(cand, inc_pack, dict(v["shuffled"], group=v.get("shuffled_group"), null_row=v.get("null_row"), null_group=v.get("null_group")), hyg, r["tags"], real=not ds.startswith("sim"))
            vals.append(dict(config=r["config"], config_sha=r["config_sha"], tags=r["tags"], search=r["search"], val=v["val"], auc_val=v["auc"],
                             escapes=v["escapes"], shuffled=v["shuffled"], shuffled_group=v.get("shuffled_group"), null_row=v.get("null_row"), null_group=v.get("null_group"), gates=ge))
        inc_gates = gates.evaluate(inc_pack, None, dict(inc_v["shuffled"], group=inc_v.get("shuffled_group"), null_row=inc_v.get("null_row"), null_group=inc_v.get("null_group")), hyg, tags_of(ds, inc_cfg["features"]), real=not ds.startswith("sim"))   # can the baseline itself be kept?
        R["datasets"][ds] = dict(n_configs=len(res), data_sha=d["data_sha"], split_sha=d["split_sha"], looks_used=splits.looks_used(name, ds), looks_allowed=splits.MAX_LOOKS,
                                 incumbent=dict(config=inc_cfg, config_sha=inc_sha, is_batch_baseline=inc_is_baseline, val=inc_v["val"], escapes=inc_v["escapes"], shuffled=inc_v["shuffled"], search=inc_s["search"], gates=inc_gates),
                                 top_search=[dict(config=r["config"], config_sha=r["config_sha"], tags=r["tags"], auc=r["auc"], **{k: r["search"][k] for k in core.TS}) for r in sorted(res, key=lambda r: -r["search"]["1%"]["caught"])[:8]],
                                 validated=vals, triage_search=tri, hygiene=hyg)
    R.update(gates_sha=core.file_sha(os.path.join(core.SYS, "gates.py")), git=core.git_commit(), code_sha=core.code_sha(), minutes=round((time.time() - t0) / 60, 1), t=time.ctime())
    os.makedirs(f"experiments/system/reports/{name}", exist_ok=True); json.dump(R, open(f"experiments/system/reports/{name}/report.json", "w"), indent=1, default=str)
    import report; report.write(name); print("report", name, flush=True)

if __name__ == "__main__": main(sys.argv[1])
