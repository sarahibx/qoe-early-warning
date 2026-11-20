"""Readers for the files written by prepare.py (default folder: benchmark/data)."""
from pathlib import Path

import numpy as np
import pandas as pd

from .scoring import call_truth

DEFAULT = Path(__file__).resolve().parent.parent / "data"


def _dir(data):
    d = Path(data) if data else DEFAULT
    if not (d / "folds.csv").exists():
        raise SystemExit(f"{d}: no benchmark data; run  python benchmark/prepare.py --dest <data folder>  first")
    return d


def load_labels(app, data=None):
    """call_id -> aligned per-second received frame rate (NaN = no label)."""
    L = pd.read_csv(_dir(data) / f"labels_{app}.csv")
    return {c: g.sort_values("second").fps.to_numpy(float) for c, g in L.groupby("call_id")}


def load_truth(app, data=None):
    """call_id -> dict(n, on, v): length, onset seconds, scored-second mask."""
    return {c: call_truth(f) for c, f in load_labels(app, data).items()}


def load_folds(app, data=None):
    """Columns draw, call_id, test_fold (0-4). Fold k is tested with the model trained without folds k and k + 1;
    fold k + 1 (mod 5) is its validation fold."""
    f = pd.read_csv(_dir(data) / "folds.csv")
    return f[f.app == app].reset_index(drop=True)


def load_features(app, data=None):
    """call_id -> (seconds x 32) array of the IP/UDP features, and the column names."""
    X = pd.read_csv(_dir(data) / f"features_{app}.csv.gz")
    cols = [c for c in X.columns if c not in ("call_id", "second")]
    return {c: g.sort_values("second")[cols].to_numpy(float) for c, g in X.groupby("call_id")}, cols


def training_targets(truth, h):
    """y[s] = 1 iff an alarm at row s would credit an onset at horizon h (s + h + 1 <= t <= s + 11)."""
    from .scoring import window
    y = np.zeros(truth["n"], int)
    for t in truth["on"]:
        lo, hi = window(int(t), h)
        lo = max(0, lo)
        if hi >= lo:
            y[lo:hi + 1] = 1
    return y
