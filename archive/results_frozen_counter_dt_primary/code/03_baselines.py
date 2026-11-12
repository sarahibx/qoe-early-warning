"""Item 4 -- first result: trivial baselines vs logistic regression, IP/UDP-only features.

Protocol (matches the report):
  * call-level splits only (60/20/20 by *group*), repeated --repeats times with different seeds
  * features at second s use packets up to the end of second s; the target is "an onset happens
    between h and L seconds later" (h in {1,3,5}, L=10)
  * alarm threshold, scaler and model are fit WITHOUT the test calls
  * event-level metrics via qoe_common.score_call / aggregate (see the alarm-matching rule)

Usage: python 03_baselines.py --manifest manifest.csv --app meet --out results/
       (--app defaults to the application with the most onsets; --features rtp adds RTP columns)
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import qoe_common as Q

HORIZONS = (1, 3, 5)
RTP_COLS = ["rtp_uniq_ts", "rtp_markers", "rtp_ooo"]


def feature_cols(calls, kind):
    cols = [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    if kind == "rtp":
        cols += [c for c in RTP_COLS if c in calls[0].X.columns]
    return cols


def split_groups(calls, rng, tries=200):
    groups = sorted({c.group for c in calls})
    ev = {g: sum(len(Q.detect_events(c.fps)[0]) for c in calls if c.group == g) for g in groups}
    for _ in range(tries):
        rng.shuffle(groups)
        n = len(groups)
        a, b = int(round(0.6 * n)), int(round(0.8 * n))
        tr, va, te = groups[:a], groups[a:b], groups[b:]
        if all(sum(ev[g] for g in part) > 0 for part in (tr, va, te)):
            return set(tr), set(va), set(te)
    return None


def prep(c, cols, h):
    on, en, _ = Q.detect_events(c.fps)
    v = Q.valid_mask(c.fps, on, en)
    y = Q.make_targets(len(c.fps), on, h, Q.LEAD_MAX_S)
    return dict(X=c.X[cols].to_numpy(float), y=y, v=v, on=on, bytes_rel=c.X["bytes_rel10"].to_numpy(float))


def run_method(name, model_fn, tr, va, te, h, rng):
    if name == "majority":                         # always predicts "no event"
        parts = [Q.score_call(np.array([], int), d["on"], d["v"], h) for d in te]
        return Q.aggregate(parts)
    if name == "random_matched":                   # Bernoulli alarms at the training positive rate
        p = np.mean(np.concatenate([d["y"][d["v"]] for d in tr]))
        res = []
        for _ in range(20):
            parts = [Q.score_call(Q.fire_alarms(rng.random(len(d["y"])) < p, d["v"]), d["on"], d["v"], h) for d in te]
            res.append(Q.aggregate(parts))
        return {k: float(np.nanmean([r[k] for r in res])) for k in res[0]}
    if name == "traffic_change":                   # non-learning: score = relative byte-rate drop
        sc = lambda d: np.clip(1.0 - d["bytes_rel"], 0, 1)
    else:                                          # learned model
        Xtr = np.concatenate([d["X"][d["v"]] for d in tr])
        ytr = np.concatenate([d["y"][d["v"]] for d in tr])
        m = model_fn().fit(Xtr, ytr)
        sc = lambda d: m.predict_proba(d["X"])[:, 1]
    thr = Q.pick_threshold([sc(d) for d in va], [d["v"] for d in va], [d["on"] for d in va], h)
    parts = [Q.score_call(Q.fire_alarms(sc(d) >= thr, d["v"]), d["on"], d["v"], h) for d in te]
    return Q.aggregate(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--app", default=None)
    ap.add_argument("--dataset", default=None, help="restrict to in_lab or real_world")
    ap.add_argument("--features", choices=["ipudp", "rtp"], default="ipudp")
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--out", default="results")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--rf", action="store_true", help="also run a random forest")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    man = Q.read_manifest(a.manifest)
    calls, fails = Q.load_all(man, a.cache, with_rtp=(a.features == "rtp"))
    if fails:
        print(f"!! {len(fails)} calls failed to load; first: {fails[0]}")
    if a.dataset:
        calls = [c for c in calls if c.dataset == a.dataset]
    if a.app is None:
        cnt = {}
        for c in calls:
            cnt[c.app] = cnt.get(c.app, 0) + len(Q.detect_events(c.fps)[0])
        a.app = max(cnt, key=cnt.get)
        print(f"--app not given: using '{a.app}' (most onsets: {cnt})")
    calls = [c for c in calls if c.app == a.app]
    n_ev = sum(len(Q.detect_events(c.fps)[0]) for c in calls)
    print(f"{a.app}: {len(calls)} calls, {n_ev} onsets")
    if n_ev < 10:
        print("!! fewer than 10 onsets -- numbers will be very noisy; report them descriptively.")

    cols = feature_cols(calls, a.features)
    methods = {"majority": None, "random_matched": None, "traffic_change": None,
               "logreg": lambda: make_pipeline(StandardScaler(), LogisticRegression(
                   class_weight="balanced", max_iter=2000))}
    if a.rf:
        methods["random_forest"] = lambda: RandomForestClassifier(
            n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample", n_jobs=-1, random_state=0)

    recs = []
    for r in range(a.repeats):
        rng = np.random.default_rng(1000 + r)
        sp = split_groups(calls, rng)
        if sp is None:
            print("!! could not build a call-level split with events in train/val/test; need more calls/events")
            return
        for h in HORIZONS:
            data = {c.call_id: prep(c, cols, h) for c in calls}
            parts = [[data[c.call_id] for c in calls if c.group in s] for s in sp]
            for name, fn in methods.items():
                res = run_method(name, fn, *parts, h, rng)
                recs.append(dict(repeat=r, horizon=h, method=name, **res))
    raw = pd.DataFrame(recs)
    raw.to_csv(out / f"baselines_raw_{a.app}_{a.features}.csv", index=False)

    metrics = ["precision", "recall", "f1", "fa_per_hour", "median_lead_s"]
    g = raw.groupby(["horizon", "method"])
    mean, sd = g[metrics].mean(), g[metrics].std()
    tab = mean.copy()
    tab["test_events/repeat"] = g["events"].mean()
    tab = tab.reset_index()
    tab.to_csv(out / f"baselines_{a.app}_{a.features}.csv", index=False)
    pretty = tab.copy()
    for m_ in ("precision", "recall", "f1"):
        pretty[m_] = [f"{x:.2f}$\\pm${s:.2f}" if not np.isnan(x) else "--" for x, s in zip(mean[m_], sd[m_].fillna(0))]
    pretty = pretty[["horizon", "method", "precision", "recall", "f1", "fa_per_hour", "median_lead_s"]]
    pretty.columns = ["h_s", "method", "precision", "recall", "F1", "FA_per_h", "med_lead_s"]
    (out / f"baselines_{a.app}_{a.features}.tex").write_text(Q.df_to_tex(
        pretty, f"First results, {a.app}, {a.features.upper()} features; mean$\\pm$sd over {a.repeats} call-level splits.",
        "tab:first"))
    if a.features == "ipudp":                    # generic name used by the report template
        (out / "baselines_first.tex").write_text((out / f"baselines_{a.app}_{a.features}.tex").read_text())
    print(tab.to_string(index=False))
    print("\nNOTE: events in one call are not independent and test sets are tiny; sd across splits is a"
          " rough spread, not a confidence interval.")


if __name__ == "__main__":
    main()
