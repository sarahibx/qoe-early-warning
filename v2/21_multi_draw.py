"""Headline metrics over several fold draws, reported as the mean across draws.

A single fold draw (05_cv_eval repeat 0) can sit anywhere in the spread of fold assignments; for Meet it is the
best of five. Here every headline metric is computed for each draw r = 0..R-1 (folds and random scores seeded
2000 + r exactly as 05_cv_eval, via 20_lead_impairment.run) and summarised as
  * mean across draws (the primary number) and the min-max range across draws;
  * a 95% CI for that mean: call-level bootstrap with the SAME resampled calls in every draw (seed 12345), the
    statistic computed per draw on the resample and averaged over draws. Paired differences use the same
    resamples. The CI reflects which calls were sampled given these R draws; the range shows the fold-draw spread.
Metrics: valF1 / fa5 / fa10 / fa20 event-F1, recall, precision, FA/h (masked hours excluded) and strict FA/h
(every unmatched alarm over every monitored hour), for all methods and rate-matched random -- every threshold is
chosen on the validation fold, so ("thr", "faNN", m, h, "recall") is recall at NN FA/h with the test FA/h beside it;
oracle recall at 5/10/20 FA/h from the pooled out-of-fold test curve (kind "curve", labelled oracle); and, at every
h, the share of onsets warned with delivered warning (t - s - 1 - 0.083 s) >= 3 s and >= 5 s (kind "dw"), for the
models and the validation-calibrated random control vr_ (primary) -- differences model - vr_ and model - rm_.

Usage:
  python 21_multi_draw.py --manifest manifest.csv --app meet --cache <dir> --draw 3      (one draw -> pickle)
  python 21_multi_draw.py --combine --apps meet teams webex --draws 5                    (summary tables)
Outputs: results/multidraw/<app>_draw<r>.pkl, results/multidraw_<app>.csv, results/multidraw_pairwise_<app>.csv
"""
import argparse
import importlib.util
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

_spec = importlib.util.spec_from_file_location("lead20", Path(__file__).with_name("20_lead_impairment.py"))
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)
cv = H.cv
DW = Q.DW_SHARES                      # delivered-warning share thresholds (s)
REAL = ["traffic_change", "logreg", "random_forest", "hgb"]


def dw_arrays(pc, cids, idx):
    """Share of onsets warned with delivered warning >= x s (score_call's warned_dw<x>; for vr_ the mean over its
    seeds): point and bootstrap arrays (resampled calls = idx)."""
    ev = np.array([pc[c]["events"] for c in cids], float)
    out = {}
    for x in DW:
        cnt = np.array([pc[c][f"warned_dw{x}"] for c in cids], float)
        E = ev[idx].sum(1)
        with np.errstate(all="ignore"):
            out[x] = (cnt.sum() / ev.sum(), np.where(E > 0, cnt[idx].sum(1) / E, np.nan))
    return out


def one_draw(a):
    man, base, cids, parts, oof = L.run(a)
    cids = sorted(cids)
    B = a.boot
    idx = cv.boot_idx(len(cids), B)
    res = {"n_calls": len(cids), "n_onsets": int(sum(len(base[c]["on"]) for c in cids)), "metrics": {}}
    M = res["metrics"]
    for (rule, m, h), pc in parts.items():
        pl = [pc[c] for c in cids]
        st = {}
        b = cv.boot(pl, B, store=st, key=0)
        for k in ("f1", "recall", "precision", "fa_per_hour", "fa_per_hour_strict"):
            M[("thr", rule, m, h, k)] = (b[k], st[0][k])
        if m != "random":
            for x, (p, arr) in dw_arrays(pc, cids, idx).items():
                M[("dw", rule, m, h, f"ge{x}")] = (p, arr)
    for (m, h), sc in oof.items():
        pt, bs = H.curve_recall(sc, base, cids, h, B)
        for bud in H.BUDGETS:
            M[("curve", "oracle", m, h, f"recall_at{bud}")] = (pt[bud], np.asarray(bs[bud], float))
    out = Path(a.out) / "multidraw"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{a.app}_draw{a.repeat}.pkl", "wb") as f:
        pickle.dump(res, f)
    f1 = M[("thr", "valF1", "random_forest", 1, "f1")][0]
    print(f"{a.app} draw {a.repeat}: {res['n_onsets']} onsets, RF h=1 valF1 F1 {f1:.3f}", flush=True)


def combine(a):
    out = Path(a.out)
    for app in a.apps:
        draws = [pickle.load(open(out / "multidraw" / f"{app}_draw{r}.pkl", "rb")) for r in range(a.draws)]
        keys = draws[0]["metrics"].keys()
        rows = []
        for k in keys:
            pts = np.array([d["metrics"][k][0] for d in draws], float)
            arr = np.nanmean(np.stack([d["metrics"][k][1] for d in draws]), axis=0)
            lo, hi = cv.ci(arr)
            rows.append(dict(app=app, kind=k[0], rule=k[1], method=k[2], h=k[3], metric=k[4], mean=np.nanmean(pts),
                             min=np.nanmin(pts), max=np.nanmax(pts), ci_lo=lo, ci_hi=hi, draw0=pts[0],
                             per_draw=json.dumps([None if np.isnan(p) else round(float(p), 4) for p in pts])))
        D = pd.DataFrame(rows)
        D.to_csv(out / f"multidraw_{app}.csv", index=False)
        # paired differences of the across-draw mean (same resamples in every draw)
        prow = []

        def diff(ka, kb, label):
            if ka not in draws[0]["metrics"] or kb not in draws[0]["metrics"]:      # smoke runs: fewer models
                return
            pa = np.array([d["metrics"][ka][0] for d in draws]) - np.array([d["metrics"][kb][0] for d in draws])
            arr = np.nanmean(np.stack([d["metrics"][ka][1] - d["metrics"][kb][1] for d in draws]), axis=0)
            lo, hi = cv.ci(arr)
            prow.append(dict(app=app, comparison=label, kind=ka[0], rule=ka[1], h=ka[3], metric=ka[4], a=ka[2], b=kb[2],
                             mean_diff=float(np.nanmean(pa)), ci_lo=lo, ci_hi=hi, min_diff=float(np.nanmin(pa)),
                             max_diff=float(np.nanmax(pa))))
        for h in cv.HORIZONS:
            for i, x in enumerate(REAL):
                for y in REAL[i + 1:]:
                    diff(("thr", "valF1", y, h, "f1"), ("thr", "valF1", x, h, "f1"), "model vs model")
                    diff(("curve", "oracle", y, h, "recall_at20"), ("curve", "oracle", x, h, "recall_at20"), "model vs model")
                diff(("thr", "valF1", x, h, "f1"), ("thr", "valF1", f"vr_{x}", h, "f1"), "vs validation-calibrated random")
                diff(("thr", "valF1", x, h, "f1"), ("thr", "valF1", f"rm_{x}", h, "f1"), "vs rate-matched random")
                diff(("curve", "oracle", x, h, "recall_at20"), ("curve", "oracle", "random", h, "recall_at20"), "vs random")
        for rule in ("valF1", "fa20"):
            for x in REAL:
                for h in cv.HORIZONS:
                    for g in DW:
                        ka = ("dw", rule, x, h, f"ge{g}")
                        if ka in draws[0]["metrics"]:
                            diff(ka, ("dw", rule, f"vr_{x}", h, f"ge{g}"), "vs validation-calibrated random")
        P = pd.DataFrame(prow)
        P.to_csv(out / f"multidraw_pairwise_{app}.csv", index=False)
        meta = dict(app=app, draws=a.draws, seeds=[2000 + r for r in range(a.draws)], bootstrap_seed=cv.BOOT_SEED,
                    n_onsets=[d["n_onsets"] for d in draws], n_calls=[d["n_calls"] for d in draws],
                    ci="call-level bootstrap, same resampled calls in every draw, statistic averaged over draws")
        (out / f"multidraw_{app}_meta.json").write_text(json.dumps(meta, indent=2))
        s = D[(D.kind == "thr") & (D.rule == "valF1") & (D.h == 1) & (D.metric == "f1")]
        print(app, s[["method", "mean", "min", "max", "ci_lo", "ci_hi", "draw0"]].round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifest.csv")
    ap.add_argument("--app")
    ap.add_argument("--apps", nargs="+", default=["meet", "teams", "webex"])
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--cache")
    ap.add_argument("--variant", default="down")
    ap.add_argument("--label-shift", type=int, default=1)
    ap.add_argument("--draw", type=int, dest="repeat", default=0)
    ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--models", nargs="+", default=None, help="smoke runs: learned models to train (default all)")
    ap.add_argument("--horizons", nargs="+", type=int, default=None, help="smoke runs: horizons (default 1 3 5)")
    Q.add_protocol_args(ap)
    a = ap.parse_args()
    a.protocol = Q.protocol_from_args(a)
    combine(a) if a.combine else one_draw(a)


if __name__ == "__main__":
    main()
