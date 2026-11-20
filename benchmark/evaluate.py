"""Evaluate a model's scores on the benchmark task (TASK.md).

    python benchmark/evaluate.py --scores my_scores.csv --app meet [--horizon 1] [--data benchmark/data] [--out x.csv]

Scores CSV: draw, fold, call_id, second, score (and optionally horizon). For fold k of draw r: the scores of the model
trained without folds k and k + 1, on the calls of fold k (test) and fold k + 1 (validation). Thresholds come from
the validation calls only; the test calls are scored. Prints share warned >= 3 s, recall, false alarms per hour and
the median delivered warning per budget: five-draw means with profile-level 95% CIs (B = 2000, seed 12345).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qoe_bench import scoring as S          # noqa: E402
from qoe_bench.data import load_truth, load_folds   # noqa: E402

B, SEED, K = 2000, 12345, 5


def boot_weights(n):
    R = np.random.default_rng(SEED).integers(0, n, (B, n))
    return np.stack([np.bincount(r, minlength=n) for r in R]).astype(float)


def per_call_scores(df, n_of):
    out = {}
    for (r, k, c), g in df.groupby(["draw", "fold", "call_id"], sort=False):
        x = np.full(n_of[c], np.nan)
        sec = g.second.to_numpy(int)
        x[sec] = g.score.to_numpy(float)
        out[(int(r), int(k), c)] = x
    return out


def evaluate(scores, app, horizon=1, data=None, budgets=S.BUDGETS):
    truth = load_truth(app, data)
    folds = load_folds(app, data)
    ids = sorted(truth)
    df = scores if isinstance(scores, pd.DataFrame) else pd.read_csv(scores)
    if "horizon" in df:
        df = df[df.horizon == horizon]
    df = df[df.call_id.isin(truth)]
    sc = per_call_scores(df, {c: truth[c]["n"] for c in ids})
    W = boot_weights(len(ids))
    rows = []
    for b in budgets:
        pts, bss, dws, nofold = [], [], [], 0
        for r in sorted(folds.draw.unique()):
            fo = dict(zip(folds[folds.draw == r].call_id, folds[folds.draw == r].test_fold))
            parts = {}
            for k in range(K):
                te = [c for c in ids if fo[c] == k]
                va = [c for c in ids if fo[c] == (k + 1) % K]
                missing = [c for c in te + va if (r, k, c) not in sc]
                if missing:
                    raise SystemExit(f"draw {r} fold {k}: no scores for {len(missing)} calls, e.g. {missing[0]}")
                if any(np.isnan(sc[(r, k, c)]).any() for c in te + va):
                    raise SystemExit(f"draw {r} fold {k}: every second of every call needs a score")
                t = S.threshold([sc[(r, k, c)] for c in va], [truth[c] for c in va], horizon, b)
                nofold += t is None
                for c in te:
                    fired = S.alarms(sc[(r, k, c)], t) if t is not None else np.array([], int)
                    parts[c] = S.score_call(fired, truth[c]["on"], truth[c]["v"], horizon)
            g = {k: np.array([parts[c][k] for c in ids], float) for k in ("events", "warned", "warned_dw3",
                                                                          "false_alarms", "hours")}
            pts.append(_metrics({k: v.sum() for k, v in g.items()}))
            bss.append(_metrics({k: W @ v for k, v in g.items()}))
            dws += [d for c in ids for d in parts[c]["delivered_warning_s"]]
        row = dict(app=app, horizon=horizon, budget=b, draws=len(pts), folds_no_threshold=nofold)
        for m in pts[0]:
            bs = np.nanmean(np.stack([x[m] for x in bss]), axis=0)
            row.update({m: float(np.nanmean([x[m] for x in pts])), f"{m}_lo": float(np.nanpercentile(bs, 2.5)),
                        f"{m}_hi": float(np.nanpercentile(bs, 97.5))})
        row["median_delivered_warning_s"] = float(np.median(dws)) if dws else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def _metrics(s):
    with np.errstate(all="ignore"):
        return dict(share_warned_ge3s=np.where(s["events"] > 0, s["warned_dw3"] / s["events"], np.nan),
                    recall=np.where(s["events"] > 0, s["warned"] / s["events"], np.nan),
                    false_alarms_per_hour=s["false_alarms"] / s["hours"])


def show(T):
    lines = [f"{'budget':>6}  {'warned >= 3 s (%)':>22}  {'recall (%)':>20}  {'FA/h':>18}  {'median warning (s)':>18}"]
    for _, r in T.iterrows():
        p = lambda m, s=100: f"{s * r[m]:5.1f} [{s * r[m + '_lo']:4.1f}, {s * r[m + '_hi']:4.1f}]"
        lines.append(f"{int(r.budget):>6}  {p('share_warned_ge3s'):>22}  {p('recall'):>20}  "
                     f"{p('false_alarms_per_hour', 1):>18}  {r.median_delivered_warning_s:>18.2f}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scores", required=True)
    ap.add_argument("--app", required=True, choices=("meet", "teams"))
    ap.add_argument("--horizon", type=int, default=1, choices=S.HORIZONS)
    ap.add_argument("--data", default=None, help="folder written by prepare.py (default benchmark/data)")
    ap.add_argument("--out", default=None, help="also write the table to this CSV")
    a = ap.parse_args()
    T = evaluate(a.scores, a.app, a.horizon, a.data)
    print(f"{a.app}, h = {a.horizon} s; primary endpoint: warned >= 3 s at 10 FA/h")
    print(show(T))
    if a.out:
        T.to_csv(a.out, index=False)


if __name__ == "__main__":
    main()
