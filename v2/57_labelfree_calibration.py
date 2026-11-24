"""R3 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: label-free threshold calibration for Meet <-> Teams transfer.

Transfer folds and source models as in 34_transfer.py (union-profile folds, seed 2000 + draw; random forest on the source
application's training calls; IP/UDP; h = 1). Target alarm rate r = alarms per monitored hour of the source model at
its fa10 threshold on the source validation calls. On n_u unlabelled target calls outside the test fold, the threshold
is set so that the source model's alarm rate (alarm policy with cooldown, every second after the startup) is closest
to r (ties to the higher threshold); no target label is used. Secondary: fixed rate of 10 alarms per monitored hour.
n_u in {5, 10, 20, 40, all}; subsets drawn with seed 7000 + 100 x draw + 10 x repeat + fold, 4 repeats per draw.
The source-threshold condition must reproduce the transfer experiment's per-call results exactly (asserted).

Usage (from v2/): python 57_labelfree_calibration.py --draw 0 ; python 57_labelfree_calibration.py --combine
Outputs: results/final/r3/draw<r>.pkl ; --combine: results/final/r3_labelfree.csv, r3_labelfree_subsets.csv
"""
import argparse
import importlib.util
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import final_common as F
import qoe_common as Q

_spec = importlib.util.spec_from_file_location("t34", Path(__file__).with_name("34_transfer.py"))
t34 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t34)
cv = H.cv
OUT = F.OUT / "r3"
NUS, REPEATS = (5, 10, 20, 40), 4


def mon_hours(base, calls):
    return sum(Q.monitored(base[c]["n"]).sum() for c in calls) / 3600.0


def rate(sc, calls, t, hours):
    return sum(len(Q.alarm_list(sc[c], t)) for c in calls) / hours


def rate_matched_threshold(sc, base, calls, r):
    """Threshold over the distinct monitored scores of `calls` whose alarm rate per monitored hour is closest to r
    (binary search, the rate falls as the threshold rises; ties to the higher threshold)."""
    hours = mon_hours(base, calls)
    u = np.unique(np.concatenate([sc[c][Q.monitored(base[c]["n"])] for c in calls]))
    lo, hi = 0, len(u) - 1                     # find the smallest index with rate <= r
    if rate(sc, calls, u[hi], hours) > r:
        return float(u[hi])
    while lo < hi:
        mid = (lo + hi) // 2
        if rate(sc, calls, u[mid], hours) <= r:
            hi = mid
        else:
            lo = mid + 1
    if lo == 0:
        return float(u[0])
    r_hi, r_lo = rate(sc, calls, u[lo], hours), rate(sc, calls, u[lo - 1], hours)
    return float(u[lo]) if abs(r_hi - r) <= abs(r_lo - r) else float(u[lo - 1])


def run(a):
    t0 = time.time()
    base = t34.build("../manifest.csv", F.CACHE)
    Y = {c: Q.make_targets(d["n"], d["on"], 1, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in t34.APPS}
    tr_ref = pickle.load(open(Path("results/transfer") / f"transfer_draw{a.draw}.pkl", "rb"))["stats"]
    out = {}
    for T in t34.APPS:
        S = "teams" if T == "meet" else "meet"
        fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + a.draw, balance_ids=ids[T])
        parts = {}
        rates = []
        for k in range(cv.K):
            te = [c for c in ids[T] if fold_of[c] == k]
            pool = [c for c in ids[T] if fold_of[c] != k]
            tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
            va = [c for c in ids[S] if fold_of[c] == (k + 1) % cv.K]
            m = t34.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                             np.concatenate([Y[c][base[c]["v"]] for c in tr]))
            allc = va + te + pool
            cuts = np.cumsum([base[c]["n"] for c in allc])[:-1]
            sc = dict(zip(allc, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in allc]))[:, 1], cuts)))
            thr_src = H.fold_thresholds(sc, base, va, 1, rules=("fa10",))["fa10"]
            r = rate(sc, va, thr_src, mon_hours(base, va))
            rates.append(dict(fold=k, source_threshold=thr_src, source_val_alarm_rate=r))

            def score(t, key):
                for c in te:
                    parts.setdefault(key, {})[c] = Q.score_call(Q.alarm_list(sc[c], t), base[c]["on"], base[c]["v"], 1)
            score(thr_src, ("source threshold", "all", 0))
            for target, rr in (("matched", r), ("10/h", 10.0)):
                score(rate_matched_threshold(sc, base, pool, rr), (f"label-free ({target})", "all", 0))
                for nu in NUS:
                    for rep in range(REPEATS):
                        rng = np.random.default_rng(7000 + 100 * a.draw + 10 * rep + k)
                        sub = [pool[i] for i in rng.choice(len(pool), nu, replace=False)]
                        score(rate_matched_threshold(sc, base, sub, rr), (f"label-free ({target})", nu, rep))
            print(f"  {T} draw {a.draw} fold {k + 1}/5 ({time.time() - t0:.0f} s)", flush=True)
        ref = tr_ref[(T, "parts")][("transfer", "fa10")]
        bad = [c for c in ids[T] if (parts[("source threshold", "all", 0)][c]["alarm_times"], parts[("source threshold",
               "all", 0)][c]["warned_dw3"]) != (ref[c]["alarm_times"], ref[c]["warned_dw3"])]
        assert not bad, f"{T}: source threshold does not reproduce the transfer experiment ({len(bad)} calls)"
        out[T] = dict(parts=parts, rates=rates)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "R3", t0, dict(draw=a.draw, n_unlabelled=list(NUS) + ["all"],
                                                                  subset_seed="7000 + 100 x draw + 10 x repeat + fold",
                                                                  rates={T: v["rates"] for T, v in out.items()}))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    t0 = time.time()
    D = [pickle.load(open(OUT / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    TR = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in F.DRAWS]
    rows, srows = [], []
    for T in t34.APPS:
        ids = TR[0][(T, "order")]
        W = F.weights(len(ids))
        conds = {"in-app": [t[(T, "parts")][("in-app", "fa10")] for t in TR],
                 "transfer (source threshold)": [d[T]["parts"][("source threshold", "all", 0)] for d in D],
                 "label-free (matched rate), all unlabelled": [d[T]["parts"][("label-free (matched)", "all", 0)] for d in D],
                 "label-free (10/h), all unlabelled": [d[T]["parts"][("label-free (10/h)", "all", 0)] for d in D]}
        R = {k: F.five_draw(v, ids, W) for k, v in conds.items()}
        for k, x in R.items():
            row = dict(target=T, condition=k)
            for m in ("share_ge3", "recall", "fa_per_hour"):
                lo, hi = F.ci(x[m][2])
                row.update({m: x[m][0], f"{m}_lo": lo, f"{m}_hi": hi})
            for ref in ("transfer (source threshold)", "in-app"):
                if k.startswith("label-free"):
                    for m in ("share_ge3", "fa_per_hour"):
                        lo, hi = F.ci(x[m][2] - R[ref][m][2])
                        row.update({f"{m}_minus_{ref.split()[0]}": x[m][0] - R[ref][m][0],
                                    f"{m}_minus_{ref.split()[0]}_lo": lo, f"{m}_minus_{ref.split()[0]}_hi": hi})
            rows.append(row)
        rates = [x["source_val_alarm_rate"] for d in D for x in d[T]["rates"]]
        rows[-1]["note"] = f"source validation alarm rate: median {np.median(rates):.1f}/h (range {min(rates):.1f}-{max(rates):.1f})"
        for target in ("matched", "10/h"):
            for nu in NUS:
                vals = []
                for d in D:
                    for rep in range(REPEATS):
                        g = Q.aggregate(list(d[T]["parts"][(f"label-free ({target})", nu, rep)].values()))
                        P = d[T]["parts"][(f"label-free ({target})", nu, rep)].values()
                        vals.append((sum(p["warned_dw3"] for p in P) / g["events"], g["fa_per_hour"]))
                v = np.array(vals)
                srows.append(dict(target=T, rate=target, n_unlabelled=nu, repeats=len(v), share_ge3=v[:, 0].mean(),
                                  share_p10=np.quantile(v[:, 0], .1), share_p90=np.quantile(v[:, 0], .9),
                                  fa_per_hour=v[:, 1].mean(), fa_p10=np.quantile(v[:, 1], .1),
                                  fa_p90=np.quantile(v[:, 1], .9)))
    T_, S_ = pd.DataFrame(rows), pd.DataFrame(srows)
    T_.to_csv(F.OUT / "r3_labelfree.csv", index=False)
    S_.to_csv(F.OUT / "r3_labelfree_subsets.csv", index=False)
    F.write_meta(F.OUT / "r3_labelfree_meta.json", "R3 combine", t0)
    pd.set_option("display.width", 260)
    k = T_.copy()
    for c in [c for c in T_.columns if c.startswith(("share", "recall"))]:
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))
    k = S_.copy()
    for c in [c for c in S_.columns if c.startswith("share")]:
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
