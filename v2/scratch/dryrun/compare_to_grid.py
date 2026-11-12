"""Dry run (scratch/dryrun: every model) vs the scratch grid's received + corrected cell on the rebuilt caches
(05: scratch/grid_rebuilt/received_corrected, run on the rebuilt caches; 20 and 21 were run only on the old,
pre-stable-sort caches: scratch/grid/received_corrected and scratch/grid/md_received_corrected; random forest only). Every row of every grid CSV must appear in the dry-run CSV with the same key cells (text columns, h, and
the other integer-like key columns) and identical numbers; the dry run has extra rows for the other models.
Usage (from v2/): python scratch/dryrun/compare_to_grid.py -> scratch/dryrun/reproduction.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("scratch/dryrun")
PAIRS = [(Path("scratch/grid_rebuilt/received_corrected"), "cv_*.csv"), (Path("scratch/grid/received_corrected"),
         "[!c]*.csv"), (Path("scratch/grid/md_received_corrected"), "*.csv")]
KEYS = ("h", "horizon", "lead_min", "share_ge", "seed", "seeds", "level", "draw", "budget", "k")


def keycols(x):
    k = [c for c in x.columns if x[c].dtype == object]
    return k + [c for c in KEYS if c in x.columns and c not in k]


res = {}
for g_dir, pat in PAIRS:
    for f in sorted(g_dir.glob(pat)):
        g = D / f.name
        name = f"{g_dir.parent.name}/{g_dir.name}/{f.name}"
        if not g.exists():
            res[name] = "missing in dry run"
            continue
        x, y = pd.read_csv(f), pd.read_csv(g)
        if set(x.columns) != set(y.columns):
            res[name] = dict(exact=False, why="columns differ", only_grid=sorted(set(x.columns) - set(y.columns)),
                             only_dry=sorted(set(y.columns) - set(x.columns)))
            continue
        k = keycols(x)
        xk = x[k].astype(str).agg("|".join, axis=1) if k else pd.Series(x.index.astype(str))
        yk = y[k].astype(str).agg("|".join, axis=1) if k else pd.Series(y.index.astype(str))
        if xk.duplicated().any():                       # keys not unique: fall back to the order within each key
            xk = xk + "#" + x.groupby(xk.values).cumcount().astype(str)
            yk = yk + "#" + y.groupby(yk.values).cumcount().astype(str)
        yi = dict(zip(yk, y.index))
        miss = [v for v in xk if v not in yi]
        ym = y.loc[[yi[v] for v in xk if v in yi], x.columns].reset_index(drop=True)
        xm = x[[v in yi for v in xk]].reset_index(drop=True)
        num = [c for c in x.columns if c not in k and pd.api.types.is_numeric_dtype(x[c])]
        a, b = xm[num].to_numpy(float), ym[num].to_numpy(float)
        same_nan = np.array_equal(np.isnan(a), np.isnan(b))
        d = np.abs(a - b)
        mx = float(np.nanmax(d)) if d.size and np.isfinite(d).any() else 0.0
        txt = [c for c in x.columns if c not in num]
        same_txt = all((xm[c].astype(str) == ym[c].astype(str)).all() for c in txt)
        res[name] = dict(exact=bool(not miss and mx == 0 and same_nan and same_txt), grid_rows=len(x),
                         dry_rows=len(y), grid_rows_missing=len(miss), max_abs_diff=mx, nan_pattern_equal=same_nan,
                         keys=k)
ok = [n for n, v in res.items() if isinstance(v, dict) and v.get("exact")]
summary = dict(files=len(res), exact=len(ok), not_exact={n: v for n, v in res.items() if n not in ok})
(D / "reproduction.json").write_text(json.dumps(dict(summary=summary, files=res), indent=1, default=str))
print(json.dumps(summary, indent=1, default=str)[:4000])
