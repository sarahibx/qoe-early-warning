"""Transfer with target recalibration (docs/NEXT_STEPS_PLAN.md, Tier 1 item 2; supplementary to run 4).

Question: when a model trained on the other app fails on the target (34_transfer.py), is it the ranking or only the
threshold? Same union folds, calls, random forest and scoring as the "transfer" condition of 34_transfer.py: for
target fold k the model is trained on source-app calls of the three training folds. Only the threshold changes:
  source          fa10 on the source validation calls (= 34's transfer condition; checked)
  label-free <n>  the lowest threshold whose alarm rate on n UNLABELLED target calls is <= 10 alarms per monitored
                  hour (all alarms after the startup; no onset labels used)
  labelled <n>    fa10 rule (largest validation recall with <= 10 FA/h) on n LABELLED target calls
Calibration calls are drawn from the target's validation fold (k + 1), never from the test fold, n in {10, 20, 40}
and "all" (the whole fold, ~58 calls), 20 random subsets per n (seed 100 + draw); per-call results are averaged over
subsets. Reported against the in-app model of 34_transfer.py (same test calls, same bootstrap resamples, so the
differences are paired): share warned >= 3 s, recall, F1, FA/h reached on test; five-draw mean with CI (--combine).

Usage (from v2/):
  python 38_recalibration.py --manifest ../manifest.csv --cache <dir> --draw 0
  python 38_recalibration.py --combine [--draws 5]
"""
import argparse
import importlib.util
import json
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

warnings.filterwarnings("ignore")
cv = H.cv
_spec = importlib.util.spec_from_file_location("tr34", Path(__file__).with_name("34_transfer.py"))
TR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TR)
OUT = Path("results/transfer")
NS = (10, 20, 40, "all")
SUBSETS = 20
BUDGET = 10.0


def label_free_thr(sc, base, ids):
    """Lowest threshold with <= BUDGET alarms per monitored hour on `ids` (alarm policy of Q.alarm_list)."""
    st = Q.PRIMARY.startup
    hours = sum(max(0, len(sc[c]) - st) for c in ids) / 3600.0
    allv = np.concatenate([sc[c][st:] for c in ids])
    cand = np.unique(np.quantile(allv, np.linspace(0.5, 1.0, 201)))
    for t in cand:                                                        # ascending: first that meets the rate
        if sum(len(Q.alarm_list(sc[c], t)) for c in ids) / hours <= BUDGET:
            return t
    return np.inf


def run(a):
    base = TR.build(a.manifest, a.cache)
    h = 1
    Y = {c: Q.make_targets(d["n"], d["on"], h, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in TR.APPS}
    rng = np.random.default_rng(100 + a.draw)
    out = {}
    for T in TR.APPS:
        S = "teams" if T == "meet" else "meet"
        fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + a.draw, balance_ids=ids[T])
        conds = ["source"] + [f"{kind} {n}" for kind in ("label-free", "labelled") for n in NS]
        acc = {cd: {} for cd in conds}                  # cond -> call -> list of parts (one per subset)
        for k in range(cv.K):
            te = [c for c in ids[T] if fold_of[c] == k]
            cal = [c for c in ids[T] if fold_of[c] == (k + 1) % cv.K]
            tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
            va = [c for c in ids[S] if fold_of[c] == (k + 1) % cv.K]
            leak = {base[c]["key"] for c in te}
            assert not any(base[c]["key"] in leak for c in tr + va + cal), "profile leak"
            m = TR.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                            np.concatenate([Y[c][base[c]["v"]] for c in tr]))
            vt = va + cal + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))

            def score(cd, thr):
                for c in te:
                    acc[cd].setdefault(c, []).append(Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"],
                                                                  base[c]["v"], h))
            score("source", H.fold_thresholds(sc, base, va, h, rules=("fa10",))["fa10"])
            for n in NS:
                subsets = [cal] if n == "all" else [list(rng.choice(cal, size=min(n, len(cal)), replace=False))
                                                    for _ in range(SUBSETS)]
                for sub in subsets:
                    score(f"label-free {n}", label_free_thr(sc, base, sub))
                    score(f"labelled {n}", H.fold_thresholds(sc, base, sub, h, rules=("fa10",))["fa10"])
            print(f"  {T} fold {k + 1}/{cv.K} done", flush=True)
        srt = sorted(ids[T])
        W = cv.boot_weights(srt, a.boot)
        one = np.ones((1, len(srt)))
        for cd, per in acc.items():
            P = [per[c] for c in srt]
            A = dict(ev=np.array([np.mean([p["events"] for p in L]) for L in P]),
                     tp=np.array([np.mean([p["warned"] for p in L]) for L in P]),
                     dw3=np.array([np.mean([p["warned_dw3"] for p in L]) for L in P]),
                     fp=np.array([np.mean([Q.false_alarms(p) for p in L]) for L in P]),
                     hr=np.array([np.mean([p["hours"] for p in L]) for L in P]))
            pt, bs = TR.metrics(A, one), TR.metrics(A, W)
            out[(T, cd)] = {mn: (float(pt[mn][0]), bs[mn]) for mn in TR.METRICS}
            out[(T, cd)]["counts"] = dict(warned=float(A["tp"].sum()), false_alarms=float(A["fp"].sum()))
        out[(T, "order")] = srt
    ref = pickle.load(open(OUT / f"transfer_draw{a.draw}.pkl", "rb"))["stats"]
    check = {T: ref[(T, "transfer", "fa10")]["counts"]["warned"] == out[(T, "source")]["counts"]["warned"]
             and ref[(T, "transfer", "fa10")]["counts"]["false_alarms"] == out[(T, "source")]["counts"]["false_alarms"]
             for T in TR.APPS}
    print("source threshold reproduces 34_transfer (fa10):", check, flush=True)
    with open(OUT / f"recal_draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(dict(stats=out, check=check, draw=a.draw), fh)
    for T in TR.APPS:
        for cd in [k[1] for k in out if k[0] == T and k[1] != "order"]:
            s = out[(T, cd)]
            print(f"{T:5s} {cd:15s} share_ge3 {s['share_ge3'][0]:.3f}  recall {s['recall'][0]:.3f}  "
                  f"FA/h {s['fa_per_hour'][0]:.1f}", flush=True)


def combine(a):
    D = [pickle.load(open(OUT / f"recal_draw{r}.pkl", "rb")) for r in range(a.draws)]
    assert all(all(d["check"].values()) for d in D)
    R = [pickle.load(open(OUT / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in range(a.draws)]
    rows = []
    for T in TR.APPS:
        assert all(d["stats"][(T, "order")] == x[(T, "order")] for d, x in zip(D, R))
        conds = [k[1] for k in D[0]["stats"] if k[0] == T and k[1] != "order"]
        for cd in ["in-app"] + conds:
            get = (lambda r: R[r][(T, "in-app", "fa10")]) if cd == "in-app" else (lambda r, cd=cd: D[r]["stats"][(T, cd)])
            row = dict(target=T, condition=cd, draws=a.draws)
            for mn in TR.METRICS:
                pts = np.array([get(r)[mn][0] for r in range(a.draws)])
                lo, hi = cv.ci(np.nanmean(np.stack([get(r)[mn][1] for r in range(a.draws)]), axis=0))
                row.update({mn: pts.mean(), f"{mn}_lo": lo, f"{mn}_hi": hi, f"{mn}_min": pts.min(),
                            f"{mn}_max": pts.max()})
                if cd != "in-app":
                    dp = np.array([get(r)[mn][0] - R[r][(T, "in-app", "fa10")][mn][0] for r in range(a.draws)])
                    lo, hi = cv.ci(np.nanmean(np.stack([get(r)[mn][1] - R[r][(T, "in-app", "fa10")][mn][1]
                                                        for r in range(a.draws)]), axis=0))
                    row.update({f"{mn}_vs_inapp": dp.mean(), f"{mn}_vs_inapp_lo": lo, f"{mn}_vs_inapp_hi": hi})
            rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "recalibration.csv", index=False)
    (OUT / "recalibration_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), ns=[str(n) for n in NS], subsets=SUBSETS, budget=BUDGET, subset_seed="100 + draw")),
        indent=2, default=str))
    pd.set_option("display.width", 250)
    print(df[["target", "condition", "share_ge3", "share_ge3_vs_inapp", "share_ge3_vs_inapp_lo",
              "share_ge3_vs_inapp_hi", "recall", "f1", "fa_per_hour", "fa_per_hour_min",
              "fa_per_hour_max"]].round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--cache")
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--draws", type=int, default=5)
    a = ap.parse_args()
    if a.combine:
        combine(a)
    else:
        assert a.manifest and a.cache
        run(a)


if __name__ == "__main__":
    main()
