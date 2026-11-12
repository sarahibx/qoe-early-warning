"""Plan item 1.1: best lag between byte rate (all UDP packets) and fps, searched over -3..+3 s, per call.

Negative lag = the fps label changes AFTER the traffic changes (traffic leads). Output:
results/lag_table.csv, or --name (one row per call: dataset, app, call_id, best_lag, corr_lag0, n_sec).

Usage: python 08_lag_table.py --manifest manifest.csv --cache <dir>
"""
import argparse
from pathlib import Path

import pandas as pd

import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--max-lag", type=int, default=3)
    ap.add_argument("--variant", choices=Q.VARIANTS, default="down",
                    help="feature variant / cache: down (primary), up, both, or combined (original pipeline)")
    ap.add_argument("--out", default="results")
    ap.add_argument("--name", default="lag_table.csv", help="output file name inside --out")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    calls, fails = Q.load_all(man, a.cache, with_rtp=False, variant=a.variant)
    rows = []
    for c in calls:
        lag, c0 = Q.best_lag(c.X["bytes"].to_numpy(float), c.fps, max_lag=a.max_lag)
        rows.append(dict(dataset=c.dataset, app=c.app, call_id=c.call_id, best_lag=lag, corr_lag0=c0, n_sec=len(c.fps)))
    out = pd.DataFrame(rows)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    out.to_csv(Path(a.out) / a.name, index=False)
    for app, g in out.groupby("app"):
        print(app, len(g), "calls;", int(g.best_lag.notna().sum()), "with a lag;", g.best_lag.value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()
