"""Scratch grid on the old caches (scratch/grid) vs the same 18 runs on the stable-sort caches
(scratch/grid_rebuilt): every headline / delivered / pairwise / vr_seeds CSV compared cell by cell.
Usage (from v2/): python scratch/compare_grids.py   -> scratch/grid_rebuilt/reproduction.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

A, B = Path("scratch/grid"), Path("scratch/grid_rebuilt")
KINDS = ("headline", "delivered", "pairwise", "vr_seeds", "fa_matched")
res, worst = {}, []
for d in sorted(p for p in A.iterdir() if p.is_dir() and "_" in p.name):
    for f in sorted(d.glob("cv_*_shift1_*.csv")):
        kind = f.stem.split("_shift1_")[1]
        if kind not in KINDS:
            continue
        g = B / d.name / f.name
        if not g.exists():
            res[f"{d.name}/{f.name}"] = "missing"
            continue
        x, y = pd.read_csv(f), pd.read_csv(g)
        if x.shape != y.shape or list(x.columns) != list(y.columns):
            res[f"{d.name}/{f.name}"] = "shape differs"
            continue
        num = x.select_dtypes("number").columns
        txt = [c for c in x.columns if c not in num]
        same_txt = all((x[c].fillna("").astype(str) == y[c].fillna("").astype(str)).all() for c in txt)
        dx = np.abs(x[num].to_numpy(float) - y[num].to_numpy(float))
        nan_same = np.array_equal(np.isnan(x[num].to_numpy(float)), np.isnan(y[num].to_numpy(float)))
        mx = float(np.nanmax(dx)) if dx.size and np.isfinite(dx).any() else 0.0
        res[f"{d.name}/{f.name}"] = dict(exact=bool(mx == 0 and nan_same and same_txt), max_abs_diff=mx,
                                         text_equal=bool(same_txt), nan_pattern_equal=bool(nan_same))
        worst.append((mx, f"{d.name}/{f.name}"))
summary = dict(files=len(res), exact=sum(1 for v in res.values() if isinstance(v, dict) and v["exact"]),
               max_abs_diff=max(w[0] for w in worst) if worst else None,
               not_exact=[k for k, v in res.items() if not (isinstance(v, dict) and v["exact"])][:40])
(B / "reproduction.json").write_text(json.dumps(dict(summary=summary, files=res), indent=1))
print(json.dumps(summary, indent=1))
