"""Maintainers: export the reference models' scores in the benchmark format, evaluate them with evaluate.py and check
them against the paper's results. Needs the v2 feature cache (QOE_CACHE) and v2/results/final.

    QOE_CACHE=<cache prefix> python benchmark/make_reference.py [--methods ...]

Scores (float64, written with 17 significant digits): random forest IP/UDP (h = 1, 3, 5) and IP/UDP + RTP (h = 1),
refitted exactly as the score store (42_score_store.py); traffic-change rule; random alarms (the store's random
stream, replayed); logistic regression and histogram gradient boosting with the T7 settings; the GRU of T6.
Acceptance: the first four reproduce results/final/r1_operating_curve.csv exactly at every budget; the GRU's per-call
results at 10 FA/h are compared with T6's. Outputs: benchmark/reference/scores/*.csv.gz (not in git),
benchmark/reference/results.csv, benchmark/reference/acceptance.csv.
"""
import argparse
import importlib.util
import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
V2 = HERE.parent / "v2"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V2))
from evaluate import evaluate          # noqa: E402

REF = HERE / "reference"
ALL = ("random_forest_ipudp", "random_forest_rtp", "traffic_change", "random", "logreg", "hgb", "gru")
LABEL = {"random_forest_ipudp": "Random forest, IP/UDP", "random_forest_rtp": "Random forest, IP/UDP + RTP",
         "traffic_change": "Traffic-change rule", "random": "Random alarms", "logreg": "Logistic regression",
         "hgb": "Gradient boosting (histogram)", "gru": "GRU (11 s window)"}


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, V2 / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows_of(r, k, calls, sc, h=None):
    out = []
    for c in calls:
        d = dict(draw=r, fold=k, call_id=c, second=np.arange(len(sc[c])), score=np.asarray(sc[c], float))
        if h is not None:
            d["horizon"] = h
        out.append(pd.DataFrame(d))
    return out


def export(method, app, F, Q):
    s42, cv = F.s42, F.cv
    setting = "rtp" if method == "random_forest_rtp" else "ipudp"
    base, ge, cids, cols = s42.load_app(app, setting, F.CACHE)
    hs = (1, 3, 5) if method == "random_forest_ipudp" else (1,)
    parts = []
    t6 = _load("t6", "48_temporal_baselines.py") if method == "gru" else None
    for r in F.DRAWS:
        st = F.load_store(app, setting, r)
        rng = np.random.default_rng(2000 + r)                       # the store's stream: folds, then random scores
        folds = cv.make_folds(ge, rng, cv.K)
        rsc = {c: rng.random(base[c]["n"]) for c in cids}
        for k, fk in st["folds"].items():
            te, va, tr = fk["te"], fk["va"], fk["tr"]
            vt = va + te
            for h in hs:
                Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in tr + va}
                Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                Xall = np.concatenate([base[c]["X"] for c in vt])
                if method.startswith("random_forest"):
                    m = s42.rf().fit(Xtr, ytr)
                    sc = dict(zip(vt, np.split(m.predict_proba(Xall)[:, 1], cuts)))
                    meth = "random_forest"
                elif method == "traffic_change":
                    sc, meth = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in vt}, "traffic_change"
                elif method == "random":
                    sc, meth = {c: rsc[c] for c in vt}, "random"
                elif method in ("logreg", "hgb"):
                    import sklearn.ensemble as E
                    import sklearn.linear_model as L
                    from sklearn.pipeline import make_pipeline
                    from sklearn.preprocessing import StandardScaler
                    m = (make_pipeline(StandardScaler(), L.LogisticRegression(class_weight="balanced", max_iter=2000))
                         if method == "logreg" else
                         E.HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                                          early_stopping=False, random_state=0)).fit(Xtr, ytr)
                    sc, meth = dict(zip(vt, np.split(m.predict_proba(Xall)[:, 1], cuts))), None
                else:
                    mu, sd = Xtr.mean(0), Xtr.std(0)
                    sd[sd == 0] = 1.0
                    Wc = {c: t6.windows(base[c]["X"], mu, sd) for c in tr + vt}
                    net, _ = t6.train_gru(Xtr=np.concatenate([Wc[c][base[c]["v"]] for c in tr]), ytr=ytr,
                                          Xva=np.concatenate([Wc[c][base[c]["v"]] for c in va]),
                                          yva=np.concatenate([Y[c][base[c]["v"]] for c in va]), seed=0)
                    sc, meth = {c: t6.predict(net, Wc[c]) for c in vt}, None
                if meth is not None:                                    # identical to the stored scores
                    assert all(np.array_equal(np.asarray(sc[c], np.float32), fk["scores"][(meth, h)][c]) for c in vt), \
                        f"{method} {app} draw {r} fold {k} h {h}: differs from the score store"
                parts += rows_of(r, k, vt, sc, h if len(hs) > 1 else None)
        print(f"  {method} {app} draw {r} exported", flush=True)
    return pd.concat(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=list(ALL), choices=ALL)
    a = ap.parse_args()
    os.chdir(V2)
    import final_common as F
    import qoe_common as Q
    (REF / "scores").mkdir(parents=True, exist_ok=True)
    res_path, acc_path = REF / "results.csv", REF / "acceptance.csv"
    R = pd.read_csv(res_path) if res_path.exists() else pd.DataFrame()
    A = pd.read_csv(acc_path) if acc_path.exists() else pd.DataFrame()
    r1 = pd.read_csv(F.OUT / "r1_operating_curve.csv")
    for method in a.methods:
        for app in ("meet", "teams"):
            path = REF / "scores" / f"{method}_{app}.csv.gz"
            S = export(method, app, F, Q)
            S.to_csv(path, index=False, float_format="%.17g")
            S = pd.read_csv(path)                                       # evaluate what a user would read
            for h in sorted(S.horizon.unique()) if "horizon" in S else [1]:
                T = evaluate(S, app, int(h))
                T.insert(0, "method", LABEL[method])
                if len(R):
                    R = R[~((R.method == LABEL[method]) & (R.app == app) & (R.horizon == h))]
                R = pd.concat([R, T])
                if method in ("random_forest_ipudp", "random_forest_rtp", "traffic_change", "random"):
                    setting = "rtp" if method == "random_forest_rtp" else "ipudp"
                    meth = method.replace("_ipudp", "").replace("_rtp", "")
                    for _, t in T.iterrows():
                        ref = r1[(r1.app == app) & (r1.h == h) & (r1.setting == setting) & (r1.method == meth) &
                                 (r1.budget == t.budget)].iloc[0]
                        ok = (abs(ref.share_ge3 - t.share_warned_ge3s) < 1e-12 and
                              abs(ref.fa_per_hour - t.false_alarms_per_hour) < 1e-9)
                        A = pd.concat([A, pd.DataFrame([dict(method=LABEL[method], app=app, horizon=h, budget=t.budget,
                                                             reference="r1_operating_curve.csv", benchmark=t.share_warned_ge3s,
                                                             paper=ref.share_ge3, equal=ok)])])
                if method == "gru":
                    t6 = pd.read_csv(F.OUT / "t6_temporal_baselines.csv")
                    ref = t6[(t6.app == app) & (t6.rule == "fa10") & (t6.method == "gru")].iloc[0]
                    t = T[T.budget == 10].iloc[0]
                    A = pd.concat([A, pd.DataFrame([dict(method=LABEL[method], app=app, horizon=1, budget=10,
                                                         reference="t6_temporal_baselines.csv",
                                                         benchmark=t.share_warned_ge3s, paper=ref.share_ge3,
                                                         equal=abs(ref.share_ge3 - t.share_warned_ge3s) < 1e-12)])])
            print(f"{LABEL[method]}, {app}: evaluated", flush=True)
    R.sort_values(["app", "horizon", "method", "budget"]).to_csv(res_path, index=False)
    A.drop_duplicates(["method", "app", "horizon", "budget", "reference"], keep="last").to_csv(acc_path, index=False)
    print(A.to_string(index=False))


if __name__ == "__main__":
    main()
