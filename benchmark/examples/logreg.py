"""Add-your-model example: logistic regression on the 32 IP/UDP features, written in the score format and evaluated.
    python benchmark/examples/logreg.py --app meet"""
import argparse, sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qoe_bench.data import load_features, load_folds, load_truth, training_targets  # noqa: E402
from evaluate import evaluate, show  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--app", default="meet", choices=("meet", "teams")); app = ap.parse_args().app
X, _ = load_features(app); truth = load_truth(app); rows = []
for r, f in load_folds(app).groupby("draw"):
    fold = dict(zip(f.call_id, f.test_fold))
    for k in range(5):                     # model k: trained without fold k (test) and fold k + 1 (validation)
        tr = [c for c in X if fold[c] not in (k, (k + 1) % 5)]
        Xtr = np.concatenate([X[c][truth[c]["v"]] for c in tr])
        ytr = np.concatenate([training_targets(truth[c], 1)[truth[c]["v"]] for c in tr])
        m = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)).fit(Xtr, ytr)
        for c in [c for c in X if fold[c] in (k, (k + 1) % 5)]:
            rows.append(pd.DataFrame(dict(draw=r, fold=k, call_id=c, second=np.arange(len(X[c])),
                                          score=m.predict_proba(X[c])[:, 1])))
scores = pd.concat(rows)
scores.to_csv(f"logreg_scores_{app}.csv", index=False)
print(f"{app}: scores in logreg_scores_{app}.csv\n" + show(evaluate(scores, app)))
