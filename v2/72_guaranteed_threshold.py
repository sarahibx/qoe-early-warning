"""W1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 6): thresholds with a guaranteed false-alarm rate.

Per-call loss L_i(lam) = min(count_i(lam) / hours_i, CAP) / CAP, CAP = 60 per hour; labelled: count = false alarms,
hours = unmasked monitored hours; label-free: count = all alarms, hours = monitored hours. alpha = budget / CAP.
Candidates: the distinct monitored scores of the calibration calls and +inf. A monotonicity check over every
calibration call picks conformal risk control (CRC, monotone) or Learn-then-Test (LTT, fixed sequence from +inf
down, Hoeffding-Bentkus p-values, delta = 0.1) per version. In-application: score store (validation calls =
calibration calls). Transfer: R3 folds and source models (refitted; source fa10 threshold must equal R3's), unlabelled
target calls outside the test fold; subsets n_u = 5-40 with the R3 seeds. Random forest, IP/UDP, h = 1.

Usage (from v2/): python 72_guaranteed_threshold.py
Outputs: results/final/w1_guaranteed.csv, w1_monotonicity.csv, w1_sample_size.csv, w1_folds.csv (+ meta);
         results/final/figures/fig9_guaranteed_threshold.{pdf,png}; <cache>_w1_transfer.pkl (scores, not in git)
"""
import importlib.util
import pickle
import time
from math import e
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

import cv_helpers as H
import final_common as F
import qoe_common as Q

cv = F.cv
BUDGETS, CAP, DELTA = (2, 5, 10), 60.0, 0.1
NUS, REPEATS = (5, 10, 20, 40), 4
METH = ("random_forest", 1)


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r1 = _load("r1", "54_low_budget.py")
t34 = _load("t34", "34_transfer.py")


# ---------------------------------------------------------------- per-call loss paths and the two procedures
def call_path(s, valid, on, labelled=True):
    """Distinct monitored scores u (ascending) of one call; at each u_j as threshold: false alarms and all alarms.
    Any threshold lam gives the alarms of u_k, k = the first u_j >= lam (none beyond the last)."""
    u = np.unique(s[Q.monitored(len(s))])
    fa, al = np.zeros(len(u)), np.zeros(len(u))
    for j, t in enumerate(u):
        fired = Q.alarm_list(s, t)
        al[j] = len(fired)
        if labelled:
            fa[j] = Q.score_call(fired, on, valid, 1)["false_alarms"]
    hv = float(valid.sum()) / 3600 if labelled else np.nan
    return dict(u=u, fa=fa, al=al, hv=hv, hm=float(Q.monitored(len(s)).sum()) / 3600)


def increases(p, kind):
    f = p["fa"] if kind == "labelled" else p["al"]
    return int(np.sum(np.diff(f) > 0))


def loss_matrix(paths, C, kind):
    rows = []
    for p in paths:
        f, h = (p["fa"], p["hv"]) if kind == "labelled" else (p["al"], p["hm"])
        if not h > 0:
            continue
        cnt = np.append(f, 0.0)[np.searchsorted(p["u"], C, "left")]
        rows.append(np.minimum(cnt / h, CAP) / CAP)
    return np.array(rows)


def candidates(paths):
    return np.append(np.unique(np.concatenate([p["u"] for p in paths])), np.inf)


def hb_p(r, n, alpha):
    """Hoeffding-Bentkus p-value for H0: E L > alpha, L in [0, 1], from the mean r of n losses."""
    if r >= alpha:
        return 1.0
    h1 = (r * np.log(r / alpha) if r > 0 else 0.0) + (1 - r) * np.log((1 - r) / (1 - alpha))
    return float(min(np.exp(-n * h1), e * binom.cdf(np.ceil(n * r), n, alpha)))


def threshold(paths, kind, budget, method):
    C = candidates(paths)
    L = loss_matrix(paths, C, kind)
    n, alpha = len(L), budget / CAP
    R = L.mean(0)
    if method == "CRC":
        ok = np.flatnonzero(n / (n + 1) * R + 1 / (n + 1) <= alpha + 1e-12)
        return float(C[ok[0]]) if len(ok) else np.inf
    lam = np.inf
    for j in range(len(C) - 1, -1, -1):
        if hb_p(R[j], n, alpha) <= DELTA:
            lam = float(C[j])
        else:
            break
    return lam


def test_parts(sc, base, te, thr):
    return {c: Q.score_call(Q.alarm_list(sc[c], thr) if np.isfinite(thr) else np.array([], int),
                            base[c]["on"], base[c]["v"], 1) for c in te}


def r1_threshold(sc, base, va, b):
    """R1 rule on labelled calls `va`: protocol grid, else extended grid, else None (no alarm)."""
    vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
    rows = cv.val_table(vs, vv, vo, 1, cv.cands(vs, vv))
    if any(not np.isnan(r[1]) and r[1] <= b for r in rows):
        return cv.budget_thr(rows, b)
    return r1.extended_threshold(sc, base, va, 1, b)


# ---------------------------------------------------------------- summaries
def percall_rate(parts, ids):
    x = np.array([min(Q.false_alarms(parts[c]) / parts[c]["hours"], CAP) if parts[c]["hours"] > 0 else 0.0
                  for c in ids])
    m = np.array([parts[c]["hours"] > 0 for c in ids], float)
    return x * m, m


def summarise(conds, ids, W, fold_of_by_draw, ref):
    """conds: name -> list over draws of cid -> part. Five-draw means, CIs, paired differences against `ref`."""
    R = {k: F.five_draw(v, ids, W) for k, v in conds.items()}
    out = {}
    for k, P in conds.items():
        pc_pt, pc_bs = [], []
        within_pool, within_pc = [], []
        for r, parts in enumerate(P):
            x, m = percall_rate(parts, ids)
            pc_pt.append(x.sum() / m.sum())
            with np.errstate(all="ignore"):
                pc_bs.append((W @ x) / (W @ m))
            fo = fold_of_by_draw[r]
            for f in sorted(set(fo[c] for c in ids)):
                fc = [c for c in ids if fo[c] == f]
                a = Q.aggregate([parts[c] for c in fc])
                xf, mf = percall_rate(parts, fc)
                within_pool.append(a["fa_per_hour"] if a["hours"] > 0 else 0.0)
                within_pc.append(xf.sum() / mf.sum() if mf.sum() else 0.0)
        row = {}
        for m in ("share_ge3", "fa_per_hour", "recall"):
            lo, hi = F.ci(R[k][m][2])
            row.update({m: R[k][m][0], f"{m}_lo": lo, f"{m}_hi": hi})
        pcb = np.nanmean(np.stack(pc_bs), axis=0)
        row.update(percall_fa_per_hour=float(np.mean(pc_pt)), percall_fa_per_hour_lo=F.ci(pcb)[0],
                   percall_fa_per_hour_hi=F.ci(pcb)[1], fold_rates_pooled=within_pool, fold_rates_percall=within_pc)
        if ref is not None and k != ref:
            for m in ("share_ge3", "fa_per_hour"):
                lo, hi = F.ci(R[k][m][2] - R[ref][m][2])
                row.update({f"{m}_minus_ref": R[k][m][0] - R[ref][m][0], f"{m}_minus_ref_lo": lo,
                            f"{m}_minus_ref_hi": hi})
        out[k] = row
    return out


# ---------------------------------------------------------------- transfer scores (R3 folds and source models)
def transfer_scores():
    path = Path(f"{F.CACHE}_w1_transfer.pkl")
    if path.exists():
        return pickle.loads(path.read_bytes())
    base = t34.build("../manifest.csv", F.CACHE)
    Y = {c: Q.make_targets(d["n"], d["on"], 1, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in t34.APPS}
    out = dict(base={c: dict(on=d["on"], v=d["v"], n=d["n"]) for c, d in base.items()}, folds={})
    for r in F.DRAWS:
        ref = pickle.load(open(F.OUT / "r3" / f"draw{r}.pkl", "rb"))
        for T in t34.APPS:
            S = "teams" if T == "meet" else "meet"
            fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + r, balance_ids=ids[T])
            for k in range(cv.K):
                te = [c for c in ids[T] if fold_of[c] == k]
                pool = [c for c in ids[T] if fold_of[c] != k]
                tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
                va = [c for c in ids[S] if fold_of[c] == (k + 1) % cv.K]
                m = t34.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                                 np.concatenate([Y[c][base[c]["v"]] for c in tr]))
                allc = va + te + pool
                cuts = np.cumsum([base[c]["n"] for c in allc])[:-1]
                sc = dict(zip(allc, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in allc]))[:, 1],
                                             cuts)))
                thr = H.fold_thresholds(sc, base, va, 1, rules=("fa10",))["fa10"]
                # equal up to the last bit: the forest's multi-threaded probability sum is order-dependent (1 ulp)
                assert abs(thr - ref[T]["rates"][k]["source_threshold"]) < 1e-9, f"{T} draw {r} fold {k}: differs from R3"
                out["folds"][(r, T, k)] = dict(te=te, pool=pool, va=va, sc=sc, fold_of={c: fold_of[c] for c in ids[T]})
            print(f"  transfer scores draw {r} {T} done", flush=True)
    path.write_bytes(pickle.dumps(out))
    return out


# ---------------------------------------------------------------- main
def main():
    t0 = time.time()
    rows, mono, folds_rows, ss_rows = [], [], [], []
    # ---- calibration paths: in-application (validation calls, labelled and label-free)
    inapp = {}
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        stores = [F.load_store(app, draw=r) for r in F.DRAWS]
        paths = {}
        for r, st in enumerate(stores):
            for k, fk in st["folds"].items():
                sc = fk["scores"][METH]
                paths[(r, k)] = [call_path(sc[c], base[c]["v"], base[c]["on"]) for c in fk["va"]]
        inapp[app] = (base, cids, stores, paths)
        print(f"  {app} in-app paths ({time.time() - t0:.0f} s)", flush=True)
    TS = transfer_scores()
    tb = TS["base"]
    tpaths = {key: [call_path(f["sc"][c], tb[c]["v"], tb[c]["on"], labelled=False) for c in f["pool"]]
              for key, f in TS["folds"].items()}
    print(f"  transfer paths ({time.time() - t0:.0f} s)", flush=True)

    # ---- monotonicity check -> method per version
    method = {}
    for kind in ("labelled", "label-free"):
        sets = [("in-app", app, p) for app in inapp for p in inapp[app][3].values()]
        if kind == "label-free":
            sets += [("transfer", key[1], p) for key, p in tpaths.items()]
        tot = 0
        for setting in ("in-app", "transfer"):
            for app in ("meet", "teams"):
                calls = [x for s_, a_, P in sets if s_ == setting and a_ == app for x in P]
                if not calls:
                    continue
                inc = [increases(p, kind) for p in calls]
                tot += sum(inc)
                mono.append(dict(version=kind, setting=setting, app=app, calibration_calls=len(calls),
                                 neighbouring_pairs=sum(len(p["u"]) - 1 for p in calls), increases=sum(inc),
                                 calls_with_increase=sum(i > 0 for i in inc)))
        method[kind] = "CRC" if tot == 0 else "LTT"
    print("  methods:", method, flush=True)

    # ---- in-application evaluation
    for app, (base, cids, stores, paths) in inapp.items():
        ids = sorted(cids)
        W = F.weights(len(ids))
        fold_of = [{c: k for k, fk in st["folds"].items() for c in fk["te"]} for st in stores]
        cur_thr = [r1.thresholds(st, base, METH[0], 1)[0] for st in stores]
        for b in BUDGETS:
            conds = {"current (R1 rule)": [], "guaranteed, labelled": [], "guaranteed, label-free": []}
            nofeas = {k: 0 for k in conds}
            for r, st in enumerate(stores):
                P = {k: {} for k in conds}
                for k, fk in st["folds"].items():
                    sc = fk["scores"][METH]
                    t_cur = cur_thr[r][k][b]
                    lam = {"current (R1 rule)": np.inf if t_cur is None else t_cur,
                           "guaranteed, labelled": threshold(paths[(r, k)], "labelled", b, method["labelled"]),
                           "guaranteed, label-free": threshold(paths[(r, k)], "label-free", b, method["label-free"])}
                    for name, t in lam.items():
                        P[name].update(test_parts(sc, base, fk["te"], t))
                        nofeas[name] += int(not np.isfinite(t))
                        folds_rows.append(dict(setting="in-app", app=app, budget=b, version=name, draw=r, fold=k,
                                               threshold=t, calibration_calls=len(fk["va"])))
                for name in conds:
                    conds[name].append(P[name])
            S = summarise(conds, ids, W, fold_of, "current (R1 rule)")
            for name, row in S.items():
                rows.append(dict(setting="in-app", app=app, budget=b, version=name,
                                 method=method["labelled" if "labelled" in name else "label-free"]
                                 if name.startswith("guaranteed") else "R1 rule", folds_no_threshold=nofeas[name],
                                 **_fold_shares(row, b)))
        print(f"  {app} in-app done ({time.time() - t0:.0f} s)", flush=True)

    # ---- transfer evaluation (label-free) and sample size
    TR = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in F.DRAWS]
    R3 = [pickle.load(open(F.OUT / "r3" / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    for T in ("meet", "teams"):
        ids = TR[0][(T, "order")]
        W = F.weights(len(ids))
        fold_of = [TS["folds"][(r, T, 0)]["fold_of"] for r in F.DRAWS]
        for b in BUDGETS:
            conds = {"source threshold (R1 rule)": [], "guaranteed, label-free": []}
            nofeas = {k: 0 for k in conds}
            for r in F.DRAWS:
                P = {k: {} for k in conds}
                for k in range(cv.K):
                    f = TS["folds"][(r, T, k)]
                    t_src = r1_threshold(f["sc"], tb, f["va"], b)
                    lam = {"source threshold (R1 rule)": np.inf if t_src is None else t_src,
                           "guaranteed, label-free": threshold(tpaths[(r, T, k)], "label-free", b,
                                                               method["label-free"])}
                    for name, t in lam.items():
                        P[name].update(test_parts(f["sc"], tb, f["te"], t))
                        nofeas[name] += int(not np.isfinite(t))
                        folds_rows.append(dict(setting="transfer", app=T, budget=b, version=name, draw=r, fold=k,
                                               threshold=t, calibration_calls=len(f["pool"])))
                for name in conds:
                    conds[name].append(P[name])
            if b == 10:
                conds["R3 rate-matched (reference)"] = [d[T]["parts"][("label-free (matched)", "all", 0)] for d in R3]
                conds["in-app (transfer folds, reference)"] = [t[(T, "parts")][("in-app", "fa10")] for t in TR]
                nofeas.update({"R3 rate-matched (reference)": 0, "in-app (transfer folds, reference)": 0})
            S = summarise(conds, ids, W, fold_of, "source threshold (R1 rule)")
            for name, row in S.items():
                rows.append(dict(setting="transfer", app=T, budget=b, version=name,
                                 method=method["label-free"] if name.startswith("guaranteed") else "",
                                 folds_no_threshold=nofeas[name], **_fold_shares(row, b)))
            # sample size
            for nu in NUS:
                vals = []
                for r in F.DRAWS:
                    for rep in range(REPEATS):
                        parts = {}
                        nf = 0
                        for k in range(cv.K):
                            f = TS["folds"][(r, T, k)]
                            rng = np.random.default_rng(7000 + 100 * r + 10 * rep + k)
                            sub = [f["pool"][i] for i in rng.choice(len(f["pool"]), nu, replace=False)]
                            pth = {c: p for c, p in zip(f["pool"], tpaths[(r, T, k)])}
                            t = threshold([pth[c] for c in sub], "label-free", b, method["label-free"])
                            nf += int(not np.isfinite(t))
                            pk = test_parts(f["sc"], tb, f["te"], t)
                            parts.update(pk)
                            a = Q.aggregate(list(pk.values()))
                            vals.append(dict(within=(a["fa_per_hour"] if a["hours"] > 0 else 0.0) <= b,
                                             nofeas=not np.isfinite(t)))
                        g = Q.aggregate(list(parts.values()))
                        vals[-1]["share"] = sum(p["warned_dw3"] for p in parts.values()) / g["events"]
                        vals[-1]["fa"] = g["fa_per_hour"]
                v = pd.DataFrame(vals)
                ss_rows.append(dict(app=T, budget=b, n_unlabelled=nu, fold_subsets=len(v),
                                    share_folds_within_budget=v.within.mean(), share_no_threshold=v.nofeas.mean(),
                                    share_ge3_mean=v.share.dropna().mean(), fa_per_hour_mean=v.fa.dropna().mean(),
                                    fa_per_hour_p90=v.fa.dropna().quantile(0.9)))
        print(f"  {T} transfer done ({time.time() - t0:.0f} s)", flush=True)

    out = pd.DataFrame(rows)
    out.to_csv(F.OUT / "w1_guaranteed.csv", index=False)
    pd.DataFrame(mono).to_csv(F.OUT / "w1_monotonicity.csv", index=False)
    pd.DataFrame(ss_rows).to_csv(F.OUT / "w1_sample_size.csv", index=False)
    pd.DataFrame(folds_rows).to_csv(F.OUT / "w1_folds.csv", index=False)
    F.write_meta(F.OUT / "w1_guaranteed_meta.json", "W1", t0, dict(
        cap_per_hour=CAP, alphas={b: b / CAP for b in BUDGETS}, delta_ltt=DELTA, methods=method,
        subset_seed="7000 + 100 x draw + 10 x repeat + fold"))
    figure(out)
    pd.set_option("display.width", 250)
    show = out[[c for c in out.columns if not c.endswith(("_lo", "_hi")) and not c.startswith("fold_rates")]].copy()
    for c in [c for c in show.columns if c.startswith(("share_ge3", "recall"))]:
        show[c] = (100 * show[c]).round(1)
    print(pd.DataFrame(mono).to_string(index=False))
    print(show.round(2).to_string(index=False))
    s = pd.DataFrame(ss_rows)
    s["share_ge3_mean"] = (100 * s.share_ge3_mean).round(1)
    print(s.round(2).to_string(index=False))


def _fold_shares(row, b):
    fp, fc = row.pop("fold_rates_pooled"), row.pop("fold_rates_percall")
    return dict(row, share_folds_within_pooled=float(np.mean(np.array(fp) <= b)),
                share_folds_within_percall=float(np.mean(np.array(fc) <= b)), fold_pooled_max=float(np.max(fp)))


def figure(T):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    col = {"current (R1 rule)": "#2a78d6", "guaranteed, labelled": "#eb6834", "guaranteed, label-free": "#1baf7a"}
    off = {"current (R1 rule)": -0.25, "guaranteed, labelled": 0.0, "guaranteed, label-free": 0.25}
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, app in zip(axes, ("meet", "teams")):
        d = T[(T.setting == "in-app") & (T.app == app)]
        ax.plot([0, 11], [0, 11], color="#8a8984", lw=1, ls="--", zorder=0)
        for name, c in col.items():
            g = d[d.version == name].sort_values("budget")
            x = g.budget.to_numpy() + off[name]
            ax.errorbar(x, g.fa_per_hour, yerr=[g.fa_per_hour - g.fa_per_hour_lo, g.fa_per_hour_hi - g.fa_per_hour],
                        fmt="o", color=c, ms=6, lw=1.5, capsize=0, label=f"{name}, pooled")
            ax.plot(x, g.percall_fa_per_hour, "o", mfc="none", mec=c, ms=8, mew=1.5, label=f"{name}, per-call mean")
        ax.set_title({"meet": "Meet", "teams": "Teams"}[app])
        ax.set_xticks(BUDGETS)
        ax.set_xlabel("Budget (false alarms per hour)")
        ax.set_xlim(0.5, 11.5)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    axes[0].set_ylabel("Realised on test calls (FA/h)")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, frameon=False, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.16, 1, 1))
    for ext in ("pdf", "png"):
        fig.savefig(F.OUT / "figures" / f"fig9_guaranteed_threshold.{ext}", dpi=200,
                    **({"metadata": {"CreationDate": None}} if ext == "pdf" else {}))
    plt.close(fig)


if __name__ == "__main__":
    main()
