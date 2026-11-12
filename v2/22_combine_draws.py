"""Combine the five fold draws of the secondary analyses, as 21_multi_draw.py does for the headline.

For each metric: mean across draws (primary), min-max range across draws, and a 95% CI for the mean (call-level
bootstrap with the same resampled calls in every draw, statistic averaged over draws; see cv_helpers.draw_stats).
Paired differences are formed per draw on identical resamples and then averaged.

  estimator   results/draws/estimator_<app>_draw<r>.pkl   -> results/estimator_md_<app>.csv
  transfer    results/draws/transfer_draw<r>.pkl          -> results/transfer_md.csv
  featimp     results/draws/featimp_meet_h1_draw<r>.pkl   -> results/featimp_md_in_lab_meet_h1.csv
  impairment  results/impairment_split_<app>[_draw<r>].csv -> results/impairment_split_md_<app>.csv
              (cell shares: mean and range across draws; per-draw CIs are not combined)

Column r20 = recall at 20 FA/h. In pickles written after the 2026-10-19 alarm-policy fix it uses the fa20
threshold chosen on validation (fa20_* = FA/h reached on test, or20_* = oracle from the pooled test curve); in older
pickles r20 is the oracle.

Usage: python 22_combine_draws.py [--draws 5] [--what estimator transfer featimp impairment] [--root results]
(--root: the folder holding draws/ and the per-draw CSVs, and where the combined tables go; default results)
"""
import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H

R = Path("results")


def load(pattern, draws):
    return [pickle.load(open(R / "draws" / pattern.format(r=r), "rb"))["stats"] for r in range(draws)]


def agg(D, key, metric):
    pts = np.array([d[key][metric][0] for d in D], float)
    arr = np.nanmean(np.stack([d[key][metric][1] for d in D]), axis=0)
    lo, hi = H.ci(arr)
    return dict(mean=np.nanmean(pts), min=np.nanmin(pts), max=np.nanmax(pts), ci_lo=lo, ci_hi=hi, draw0=pts[0])


def diff(D, ka, kb, metric):
    pts = np.array([d[ka][metric][0] - d[kb][metric][0] for d in D], float)
    arr = np.nanmean(np.stack([d[ka][metric][1] - d[kb][metric][1] for d in D]), axis=0)
    lo, hi = H.ci(arr)
    return dict(mean=np.nanmean(pts), min=np.nanmin(pts), max=np.nanmax(pts), ci_lo=lo, ci_hi=hi)


def flat(prefix, d):
    return {f"{prefix}_{k}": v for k, v in d.items()}


def extras(D, key):
    """Columns that exist only in pickles written after the 2026-10-19 alarm-policy fix: strict FA/h (fas), FA/h
    reached on test at the validation fa20 threshold (fa20) and the oracle recall at 20 FA/h (or20)."""
    out = {}
    for metric, prefix in (("fa_per_hour_strict", "fas"), ("fa_at20", "fa20"), ("oracle_recall_at20", "or20")):
        if metric in D[0][key]:
            out.update(flat(prefix, agg(D, key, metric)))
    return out


def estimator(n):
    for app in ("meet", "teams", "webex"):
        D = load(f"estimator_{app}_draw{{r}}.pkl", n)
        mae = [pickle.load(open(R / "draws" / f"estimator_{app}_draw{r}.pkl", "rb"))["mae"] for r in range(n)]
        rows = []
        for (m, h) in D[0]:
            row = dict(app=app, method=m, h=h, **flat("f1", agg(D, (m, h), "f1")),
                       **flat("fa", agg(D, (m, h), "fa_per_hour")), **flat("recall", agg(D, (m, h), "recall")))
            if "recall_at20" in D[0][(m, h)]:
                row.update(flat("r20", agg(D, (m, h), "recall_at20")))
            row.update(extras(D, (m, h)))
            if m != "random_forest":
                row.update(flat("f1_minus_rf", diff(D, (m, h), ("random_forest", h), "f1")))
            rows.append(row)
        df = pd.DataFrame(rows)
        df["mae_mean"], df["mae_min"], df["mae_max"] = np.mean(mae), np.min(mae), np.max(mae)
        df.to_csv(R / f"estimator_md_{app}.csv", index=False)
        print(app, df[["method", "h", "f1_mean", "f1_min", "f1_max", "f1_minus_rf_mean", "f1_minus_rf_ci_lo",
                       "f1_minus_rf_ci_hi"]].round(3).to_string(index=False))


def transfer(n):
    D = load("transfer_draw{r}.pkl", n)
    rows = []
    for (T, cond, m, h) in D[0]:
        row = dict(target=T, condition=cond, model=m, h=h, **flat("f1", agg(D, (T, cond, m, h), "f1")),
                   **flat("fa", agg(D, (T, cond, m, h), "fa_per_hour")),
                   **flat("r20", agg(D, (T, cond, m, h), "recall_at20")), **extras(D, (T, cond, m, h)))
        if cond != "in-app":
            row.update(flat("f1_vs_inapp", diff(D, (T, cond, m, h), (T, "in-app", m, h), "f1")))
            row.update(flat("r20_vs_inapp", diff(D, (T, cond, m, h), (T, "in-app", m, h), "recall_at20")))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(R / "transfer_md.csv", index=False)
    s = df[df.h == 1]
    print(s[["target", "condition", "model", "f1_mean", "f1_min", "f1_max", "f1_vs_inapp_mean", "f1_vs_inapp_ci_lo",
             "f1_vs_inapp_ci_hi"]].round(3).to_string(index=False))


def featimp(n):
    D = load("featimp_meet_h1_draw{r}.pkl", n)
    nf = pickle.load(open(R / "draws" / "featimp_meet_h1_draw0.pkl", "rb"))["n_features"]
    rows = []
    for (m, v) in D[0]:
        row = dict(model=m, variant=v, n_features=nf.get(v), **flat("f1", agg(D, (m, v), "f1")),
                   **flat("fa", agg(D, (m, v), "fa_per_hour")), **flat("r20", agg(D, (m, v), "recall_at20")),
                   **extras(D, (m, v)))
        if v != "full":
            row.update(flat("f1_loss", diff(D, (m, "full"), (m, v), "f1")))
            row.update(flat("r20_loss", diff(D, (m, "full"), (m, v), "recall_at20")))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(R / "featimp_md_in_lab_meet_h1.csv", index=False)
    print(df[["model", "variant", "f1_mean", "f1_loss_mean", "f1_loss_ci_lo", "f1_loss_ci_hi", "f1_loss_min",
              "f1_loss_max"]].round(3).to_string(index=False))


def impairment(n):
    for app in ("meet", "teams", "webex"):
        Ds = [pd.read_csv(R / (f"impairment_split_{app}.csv" if r == 0 else f"impairment_split_{app}_draw{r}.csv"))
              for r in range(n)]
        key = ["app", "h", "rule", "method", "family", "level"]
        cat = pd.concat([d.assign(draw=r) for r, d in enumerate(Ds)])
        cols = [c for c in ("ge0", "ge3", "ge5", "ge0_random", "ge3_random", "ge5_random", "fa_per_hour",
                            "median_delivered_s") if c in cat]           # delivered-warning shares (20, v2)
        g = cat.groupby(key, sort=False)
        out = g[["calls", "onsets"]].first()
        for c in cols:
            out[f"{c}_mean"], out[f"{c}_min"], out[f"{c}_max"] = g[c].mean(), g[c].min(), g[c].max()
        out = out.reset_index()
        out.to_csv(R / f"impairment_split_md_{app}.csv", index=False)
        s = out[(out.h == 1) & (out.rule == "valF1") & (out.method == "random_forest")]
        print(app, s[["family", "level", "onsets", "ge3_mean", "ge3_min", "ge3_max"]].round(2).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--what", nargs="+", default=["estimator", "transfer", "featimp", "impairment"])
    ap.add_argument("--root", default="results", help="results folder (draws/ inside it)")
    a = ap.parse_args()
    global R
    R = Path(a.root)
    for w in a.what:
        dict(estimator=estimator, transfer=transfer, featimp=featimp, impairment=impairment)[w](a.draws)


if __name__ == "__main__":
    main()
