"""Timing proxy for the RTP setting WITHOUT training on RTP features (ground rule): the three classifiers of
05_cv_eval are fitted on one training fold (Teams, draw 0, fold 0, h = 1) and predict its validation + test calls,
once on the 32 IP/UDP columns and once on those columns plus 66 random-normal columns (98 = the width of the
--setting rtp matrix: 32 + 13 x 5 + rtp_no_video). Fastest of 3 repeats each. The ratio of wall times scales the model part of the dry run.
Usage (from v2/): python scratch/rtp_width_timing.py <cache base> -> scratch/rtp_width_timing.json
"""
import json
import sys
import time

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, ".")
import cv_helpers as H  # noqa: E402
import qoe_common as Q  # noqa: E402

base, cols, Y, _ = H.load_base("../manifest.csv", ["teams"], sys.argv[1], variant="down", shift=1)
cids = list(base)
fold_of = H.folds_for(cids, base, seed=2000)
tr = [c for c in cids if fold_of[c] not in (0, 1)]
vt = [c for c in cids if fold_of[c] in (0, 1)]
Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
ytr = np.concatenate([Y[1][c][base[c]["v"]] for c in tr])
Xvt = np.concatenate([base[c]["X"] for c in vt])
rng = np.random.default_rng(0)
REPS = 3
pad = 98 - Xtr.shape[1]
models = {
    "logreg": lambda: make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)),
    "random_forest": lambda: RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                    class_weight="balanced_subsample", n_jobs=-1, random_state=0),
    "hgb": lambda: HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                                  early_stopping=False, random_state=0),
}
out = dict(train_rows=int(len(Xtr)), predict_rows=int(len(Xvt)), ipudp_cols=int(Xtr.shape[1]), rtp_width=98)
for width, (A, B) in (("ipudp", (Xtr, Xvt)),
                      ("rtp_width", (np.hstack([Xtr, rng.normal(size=(len(Xtr), pad))]),
                                     np.hstack([Xvt, rng.normal(size=(len(Xvt), pad))])))):
    for name, mk in models.items():
        best = np.inf
        for _ in range(REPS):                                  # fastest of REPS (first runs pay thread start-up)
            t = time.perf_counter()
            m = mk().fit(A, ytr)
            m.predict_proba(B)
            best = min(best, time.perf_counter() - t)
        out[f"{name}_{width}_s"] = round(best, 2)
for name in models:
    out[f"{name}_ratio"] = round(out[f"{name}_rtp_width_s"] / out[f"{name}_ipudp_s"], 2)
tot = lambda w: sum(out[f"{n}_{w}_s"] for n in models)
out["all_models_ratio"] = round(tot("rtp_width") / tot("ipudp"), 2)
json.dump(out, open("scratch/rtp_width_timing.json", "w"), indent=1)
print(json.dumps(out, indent=1))
