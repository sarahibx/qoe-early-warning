"""Exploratory (docs/NEXT_STEPS_PLAN.md, Tier 1 item 4; not pre-registered): which onsets are predictable?

Joins every onset of the main grid with the impairment-profile fields of its call and asks which network conditions
make an onset warnable. No model is trained: per-onset outcomes come from results/main/pre_onset_state_onsets.csv
(main-grid alarms, fa10, h = 1).

Profile fields (folder name '..._f1_f2_f3_f4_f5_f6_f7-<ts>'; undocumented, meaning inferred from correlations with
observed traffic in 12_decode_profiles.py): f1 / f2 = throughput mean / spread (kbps), f3 / f4 = latency mean /
spread (ms), f5 = loss (%; non-zero for 3 of the 177 Meet and Teams onsets, so not analysed).

Definitions (fixed before any result of this analysis was seen):
  * outcome per onset and method/setting: w = share of the five fold draws in which it was warned >= 3 s.
  * cells per app, tertiles over the distinct calls that contain an onset: throughput level f1, throughput
    variability f2 / f1, latency level f3, latency variability f4. Plus the onset type of 32_pre_onset_state.py.
  * statistics per app (Meet, Teams) and pooled (within-app tertiles): mean w per cell, call-level bootstrap CI
    (B = 1000, seed 12345; an onset's call is the resampling unit), and the paired bootstrap difference
    top - bottom tertile.
  * pooled multivariable logistic regression, random forest IP/UDP: w ~ app + z(log f1) + z(f2 / f1) +
    z(log(1 + f3)) + z(log(1 + f4)) + gradual, fractional outcome (each onset enters as y = 1 with weight w and
    y = 0 with weight 1 - w), weak L2 (C = 100); odds ratio per SD with call-level bootstrap CI.
Webex (14 calls with an onset) is left out (descriptive rule).

Usage (from v2/): python 35_onset_predictability.py   -> results/main/onset_predictability{,_regression}.csv
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

import cv_helpers as H
import qoe_common as Q

cv = H.cv
D = Path("results/main")
B = 1000
OUTD = D
VARIANTS = [("random_forest", "ipudp"), ("random_forest", "rtp"), ("telemetry_rf_d0", "ipudp"),
            ("traffic_change", "ipudp")]
CELLS = {"throughput level": "f1", "throughput variability": "cv", "latency level": "f3",
         "latency variability": "f4"}


def load():
    E = pd.read_csv(D / "pre_onset_state_onsets.csv")
    E = E[E.app.isin(["meet", "teams"])]
    f = E.call_id.str.extract(r"-(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)-\d+$").astype(float)
    f.columns = [f"f{i}" for i in range(1, 8)]
    assert f.notna().all().all(), "unparsed call id"
    E = pd.concat([E, f], axis=1)
    E["cv"] = E.f2 / E.f1
    keys = ["app", "call_id", "t"]
    O = E[(E.method == "random_forest") & (E.setting == "ipudp") & (E.draw == 0)][
        keys + ["onset_type", "f1", "f2", "f3", "f4", "f5", "cv"]].reset_index(drop=True)
    for meth, st in VARIANTS:
        w = (E[(E.method == meth) & (E.setting == st)].groupby(keys).warned_ge3.agg(["mean", "size"]))
        assert (w["size"] == 5).all()
        O = O.merge(w["mean"].rename(f"w_{meth}_{st}").reset_index(), on=keys)
    for app in ("meet", "teams"):                        # tertiles over the distinct calls with an onset
        calls = O[O.app == app].drop_duplicates("call_id")
        for name, col in CELLS.items():
            q = calls[col].quantile([1 / 3, 2 / 3]).to_numpy()
            m = O.app == app
            O.loc[m, name] = np.where(O.loc[m, col] <= q[0], "low", np.where(O.loc[m, col] <= q[1], "mid", "high"))
            O.loc[m, f"{name} cut"] = f"{q[0]:.0f} / {q[1]:.0f}" if col != "cv" else f"{q[0]:.2f} / {q[1]:.2f}"
    return O


def cell_table(O):
    rows = []
    for scope in ("meet", "teams", "pooled"):
        S = O if scope == "pooled" else O[O.app == scope]
        S = S.sort_values(["call_id", "t"]).reset_index(drop=True)
        W = cv.boot_weights(list(S.call_id), B)
        for factor in list(CELLS) + ["onset_type"]:
            levels = ["low", "mid", "high"] if factor != "onset_type" else ["abrupt", "gradual"]
            for meth, st in VARIANTS:
                y = S[f"w_{meth}_{st}"].to_numpy(float)
                bs = {}
                for lv in levels:
                    m = (S[factor] == lv).to_numpy(float)
                    with np.errstate(all="ignore"):
                        bs[lv] = (W @ (m * y)) / (W @ m)
                    lo, hi = cv.ci(bs[lv])
                    rows.append(dict(scope=scope, factor=factor, level=lv, method=meth, setting=st,
                                     onsets=int(m.sum()), calls=S.loc[m > 0, "call_id"].nunique(),
                                     share_ge3=float((m * y).sum() / m.sum()), lo=lo, hi=hi,
                                     cut=S[f"{factor} cut"].iloc[0] if factor != "onset_type" and scope != "pooled"
                                     else ""))
                top, bot = levels[-1], levels[0]
                d = bs[top] - bs[bot]
                lo, hi = cv.ci(d)
                pt = rows[-1]["share_ge3"] - rows[-len(levels)]["share_ge3"]
                rows.append(dict(scope=scope, factor=factor, level=f"{top} - {bot}", method=meth, setting=st,
                                 onsets=np.nan, calls=np.nan, share_ge3=pt, lo=lo, hi=hi, cut=""))
    return pd.DataFrame(rows)


def design(S):
    z = lambda x: (x - x.mean()) / x.std()
    X = pd.DataFrame({"teams": (S.app == "teams").astype(float), "throughput level (log f1)": z(np.log(S.f1)),
                      "throughput variability (f2/f1)": z(S.cv), "latency level (log 1+f3)": z(np.log1p(S.f3)),
                      "latency variability (log 1+f4)": z(np.log1p(S.f4)),
                      "gradual onset": (S.onset_type == "gradual").astype(float)})
    return X


def fit(X, w, sw):
    Xd = np.vstack([X, X])
    y = np.r_[np.ones(len(X)), np.zeros(len(X))]
    wt = np.r_[w * sw, (1 - w) * sw]
    m = LogisticRegression(C=100, max_iter=5000).fit(Xd, y, sample_weight=wt)
    return m.coef_[0]


def regression(O):
    S = O.sort_values(["call_id", "t"]).reset_index(drop=True)
    X = design(S).to_numpy(float)
    w = S["w_random_forest_ipudp"].to_numpy(float)
    pt = fit(X, w, np.ones(len(S)))
    W = cv.boot_weights(list(S.call_id), B)
    bs = np.array([fit(X, w, W[b]) for b in range(B)])
    rows = []
    for j, name in enumerate(design(S).columns):
        lo, hi = cv.ci(bs[:, j])
        rows.append(dict(term=name, coef=pt[j], odds_ratio=np.exp(pt[j]), or_lo=np.exp(lo), or_hi=np.exp(hi)))
    return pd.DataFrame(rows), len(S), S.call_id.nunique()


def main():
    import argparse
    global B, OUTD
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default=str(D), help="output folder (results/final for the B = 2000 rerun, T9)")
    a = ap.parse_args()
    B, OUTD = a.boot, Path(a.out)
    OUTD.mkdir(parents=True, exist_ok=True)
    O = load()
    T = cell_table(O)
    T.to_csv(OUTD / "onset_predictability.csv", index=False)
    R, n, nc = regression(O)
    R.to_csv(OUTD / "onset_predictability_regression.csv", index=False)
    O.to_csv(OUTD / "onset_predictability_onsets.csv", index=False)
    (OUTD / "onset_predictability_meta.json").write_text(json.dumps(Q.provenance(dict(
        exploratory=True, bootstrap=B, bootstrap_seed=cv.BOOT_SEED, variants=VARIANTS, cells=CELLS,
        regression_onsets=n, regression_calls=nc, loss_nonzero_onsets=int((O.f5 > 0).sum()))), indent=2, default=str))
    pd.set_option("display.width", 250)
    k = T[(T.method == "random_forest") & (T.setting == "ipudp")]
    print(k.round(3).to_string(index=False))
    print(f"\nregression ({n} onsets, {nc} calls), random forest IP/UDP, odds ratio per SD:")
    print(R.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
