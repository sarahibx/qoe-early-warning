"""Estimator baseline: estimate the CURRENT fps from traffic, then alarm when the estimate drops.

Per fold (same folds, masks and scoring as 05_cv_eval.py, repeat-0 seed 2000):
  1. a gradient-boosting regressor is trained on the training calls to predict fps at second s from the
     causal features at second s (all labelled seconds after startup, including degraded ones);
  2. on validation and test calls the estimate fps_hat is run through the same onset logic as the labels:
     its own baseline = median of the last 10 non-flagged estimated seconds (>= 5 needed, >= 10 fps);
     flag at s when fps_hat[s] <= 0.6 x that baseline.
Two ways to alarm:
  * estimator_rule   fixed: alarm on every flagged second (subject to the 5 s cooldown), no tuning;
  * estimator_score  continuous score 1 - fps_hat/baseline_hat, threshold = max event-F1 on validation.
Scored at h = 1, 3, 5 exactly like the other methods; random forest from 05 on the same folds is
included for a paired comparison. Also reports the regressor's mean absolute error on test seconds.

Usage: python 10_estimator_baseline.py --manifest manifest.csv --cache <dir> [--app meet]
"""
import argparse
import json
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

warnings.filterwarnings("ignore")
EST = Q.EventDef("estimate: drop>=40%, 1s", persist=1)


def est_flags(fh):
    """Flags and relative score from an fps estimate, using the label onset logic (causal)."""
    _, _, deg, bases = Q.detect_events_ext(fh, EST)
    with np.errstate(all="ignore"):
        rel = np.where(np.isnan(bases) | (bases < EST.min_base_fps), 0.0, 1.0 - fh / bases)
    return deg.astype(float), np.nan_to_num(rel, nan=0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--app", default="meet")
    Q.add_variant_args(ap)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--draw", type=int, default=0, help="fold draw r: folds seeded 2000 + r (05_cv_eval repeat r)")
    Q.add_protocol_args(ap)
    a = ap.parse_args()
    a.protocol = Q.protocol_from_args(a)
    out = Path(a.out)
    sfx = f"_draw{a.draw}" if a.draw else ""
    base, cols, Y, _ = H.load_base(a.manifest, [a.app], a.cache, variant=a.variant, shift=a.label_shift)
    cids = list(base)
    fold_of = H.folds_for(cids, base, seed=2000 + a.draw)
    order = [c for k in range(H.K) for c in cids if fold_of[c] == k]      # order in which parts are appended
    methods = ("estimator_rule", "estimator_score", "random_forest")
    parts = {(m, h): [] for m in methods for h in H.HORIZONS}
    oof = {(m, h): {} for m in methods for h in H.HORIZONS}
    parts20 = {}                          # fa20 rule: threshold chosen on validation (recall at 20 FA/h)
    abs_err, n_err = 0.0, 0
    for k in range(H.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % H.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % H.K)]
        lab = lambda c: (~np.isnan(base[c]["fps"])) & (np.arange(base[c]["n"]) >= Q.PRIMARY.startup)
        Xr = np.concatenate([base[c]["X"][lab(c)] for c in tr])
        yr = np.concatenate([base[c]["fps"][lab(c)] for c in tr])
        reg = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=0).fit(Xr, yr)
        vt = va + te
        fh = {c: np.clip(reg.predict(base[c]["X"]), 0, None) for c in vt}
        for c in te:
            m_ = lab(c)
            abs_err += np.abs(fh[c][m_] - base[c]["fps"][m_]).sum()
            n_err += int(m_.sum())
        rule, score = {}, {}
        for c in vt:
            rule[c], score[c] = est_flags(fh[c])
        Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
        Xvt = np.concatenate([base[c]["X"] for c in vt])
        cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
        for h in H.HORIZONS:
            ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
            rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                        n_jobs=-1, random_state=0).fit(Xtr, ytr)
            sc_rf = dict(zip(vt, np.split(rf.predict_proba(Xvt)[:, 1], cuts)))
            for m, sc, fixed in (("estimator_rule", rule, True), ("estimator_score", score, False),
                                 ("random_forest", sc_rf, False)):
                if fixed:
                    parts[(m, h)] += H.score_fold(sc, base, va, te, h, fixed=True)
                else:
                    res = H.score_fold(sc, base, va, te, h, rules=("valF1", "fa20"))
                    parts[(m, h)] += res["valF1"]
                    parts20.setdefault((m, h), []).extend(res["fa20"])
                for c in te:
                    oof[(m, h)][c] = sc[c]
        print(f"fold {k + 1}/{H.K} done", flush=True)
    rows, store = [], {}
    for (m, h), pl in parts.items():
        s = H.summarise(pl, a.boot, store, (m, h))
        r = dict(app=a.app, method=m, h=h, events=s["events"], warned=s["warned"], false_alarms=s["false_alarms"],
                 precision=s["precision"], recall=s["recall"], recall_lo=s["recall_lo"], recall_hi=s["recall_hi"],
                 f1=s["f1"], f1_lo=s["f1_lo"], f1_hi=s["f1_hi"], fa_per_hour=s["fa_per_hour"],
                 median_lead_s=s["median_lead_s"])
        if m != "estimator_rule":            # a 0/1 rule has no threshold to tune and no score curve
            r.update(H.budget_summary(parts20[(m, h)], a.boot, store, (m, h)))
            pt, bs = H.curve_recall(oof[(m, h)], base, cids, h, a.boot)
            r.update(oracle_recall_at20=pt[20], oracle_recall_at20_lo=H.ci(bs[20])[0],
                     oracle_recall_at20_hi=H.ci(bs[20])[1])
        rows.append(r)
    df = pd.DataFrame(rows)
    for i, r in df.iterrows():
        d = store[(r.method, r.h)]["f1"] - store[("random_forest", r.h)]["f1"]
        rf_pt = df[(df.method == "random_forest") & (df.h == r.h)].f1.iloc[0]
        df.loc[i, "f1_minus_rf"] = r.f1 - rf_pt
        df.loc[i, "f1_minus_rf_lo"], df.loc[i, "f1_minus_rf_hi"] = H.ci(d)
    df["regressor_mae_fps"] = abs_err / max(n_err, 1)
    df.to_csv(out / f"estimator_in_lab_{a.app}{sfx}.csv", index=False)
    # per-draw pickle for 22_combine_draws.py (calls sorted by id; same resamples in every draw)
    ds = H.draw_stats(parts, order, a.boot)
    srt = sorted(cids)
    ds20 = H.draw_stats(parts20, order, a.boot)
    for (m, h) in parts:
        if m != "estimator_rule":
            ds[(m, h)]["recall_at20"] = ds20[(m, h)]["recall"]          # threshold chosen on validation
            ds[(m, h)]["fa_at20"] = ds20[(m, h)]["fa_per_hour"]         # FA/h reached on test
            pt, bs = H.curve_recall(oof[(m, h)], base, srt, h, a.boot)
            ds[(m, h)]["oracle_recall_at20"] = (pt[20], np.asarray(bs[20], float))
    (out / "draws").mkdir(parents=True, exist_ok=True)
    with open(out / "draws" / f"estimator_{a.app}_draw{a.draw}.pkl", "wb") as f:
        pickle.dump(dict(stats=ds, mae=abs_err / max(n_err, 1)), f)
    (out / f"estimator_in_lab_{a.app}{sfx}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), fold_seed=2000 + a.draw, regressor="HistGradientBoostingRegressor(max_iter=200, lr=0.1)",
        estimate_event_def=str(EST), regressor_mae_fps=abs_err / max(n_err, 1))), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(df.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
