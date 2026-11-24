"""T7 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: model-family robustness on the primary endpoint, fixed settings.

Reads the main grid's per-call results (results/main/*_parts.pkl; random forest, logistic regression and histogram
gradient boosting were trained there with fixed settings, no tuning). Per app, model and setting at fa10, h = 1:
share warned >= 3 s; model - random alarms, H2 model - traffic rule, H3 RTP - IP/UDP; five-draw means with
profile-level bootstrap CIs (B = 2000). Writes the settings table from the code of 05_cv_eval.py.

Usage (from v2/): python 49_model_families.py
Outputs: results/final/t7_model_families.csv, t7_model_settings.csv, _meta.json
"""
import importlib.util
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F

_spec = importlib.util.spec_from_file_location("c29", Path(__file__).with_name("29_combine_settings.py"))
c29 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c29)
MODELS = ("random_forest", "logreg", "hgb")


def settings_table():
    import sklearn.ensemble as E
    import sklearn.linear_model as L
    rf = E.RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=0).get_params()
    lr = L.LogisticRegression(class_weight="balanced", max_iter=2000).get_params()
    hg = E.HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                          early_stopping=False, random_state=0).get_params()
    keep = {"random_forest": (rf, ["n_estimators", "max_depth", "min_samples_leaf", "min_samples_split",
                                   "max_features", "bootstrap", "class_weight", "criterion", "random_state"]),
            "logreg (after standard scaling)": (lr, ["l1_ratio", "C", "solver", "max_iter", "class_weight"]),
            "hgb": (hg, ["max_iter", "learning_rate", "max_leaf_nodes", "max_depth", "min_samples_leaf",
                         "l2_regularization", "early_stopping", "class_weight", "random_state"])}
    return pd.DataFrame([dict(model=m, parameter=k, value=str(p[k])) for m, (p, ks) in keep.items() for k in ks])


def main():
    t0 = time.time()
    rows = []
    for app in ("meet", "teams"):
        acc, ids = {}, None
        for s in ("ipudp", "rtp"):
            for r in F.DRAWS:
                res = c29.load(Path("results/main"), app, s, r, 1)
                srt = sorted(res["order"])
                ids = ids or srt
                assert srt == ids
                pos = {c: i for i, c in enumerate(res["order"])}
                for m in MODELS + ("traffic_change", "random"):
                    pl = res["parts"]["fa10"][(m, 1)]
                    acc.setdefault((s, m), []).append({c: pl[pos[c]] for c in srt})
        W = F.weights(len(ids))
        R = {k: F.five_draw(v, ids, W) for k, v in acc.items()}
        for s in ("ipudp", "rtp"):
            for m in MODELS:
                x = R[(s, m)]
                row = dict(app=app, setting=s, model=m)
                for k in ("share_ge3", "recall", "fa_per_hour"):
                    lo, hi = F.ci(x[k][2])
                    row.update({k: x[k][0], f"{k}_lo": lo, f"{k}_hi": hi})
                comps = [("minus_random", R[(s, "random")]), ("H2_minus_traffic", R[(s, "traffic_change")])]
                if s == "rtp":
                    comps.append(("H3_rtp_minus_ipudp", R[("ipudp", m)]))
                if m != "random_forest":
                    comps.append(("minus_random_forest", R[(s, "random_forest")]))
                for nm, ref in comps:
                    lo, hi = F.ci(x["share_ge3"][2] - ref["share_ge3"][2])
                    d = x["share_ge3"][0] - ref["share_ge3"][0]
                    row.update({nm: d, f"{nm}_lo": lo, f"{nm}_hi": hi,
                                f"{nm}_decision": "above 0" if lo > 0 else "below 0" if hi < 0 else "includes 0"})
                rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "t7_model_families.csv", index=False)
    S = settings_table()
    S.to_csv(F.OUT / "t7_model_settings.csv", index=False)
    F.write_meta(F.OUT / "t7_model_families_meta.json", "T7", t0)
    pd.set_option("display.width", 250)
    k = T.copy()
    for c in [c for c in T.columns if not c.endswith("decision") and c not in ("app", "setting", "model")
              and not c.startswith("fa_")]:
        k[c] = (100 * k[c]).round(1)
    print(k.to_string(index=False))
    print(S.to_string(index=False))


if __name__ == "__main__":
    main()
