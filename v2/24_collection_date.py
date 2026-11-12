"""Does the collection date matter? (facts for protocol v2; the fold groups are not changed here)

The experiment-id date is the first field of each in-lab folder name (<date>_<app>_<profile>). It is one date
per app (each app ran as one continuous session, calls back to back in trace order), so it cannot be compared
within an app. The capture time (epoch in the packet-CSV file name) gives finer groupings: capture date in UTC,
capture date in America/Chicago (assumed lab time zone, noise-lab at UChicago), and 1-hour blocks since the
start of the app's session. Per app and grouping:
  * calls per group;
  * per call: median fps (counter_dt labels, seconds after the 10 s startup with a label) and onset count (primary
    event definition, label shift +1 s);
  * one-way intraclass correlation ICC(1) of each per-call value with date as the group (unequal group sizes,
    n0 correction), with a permutation p-value (dates shuffled across the app's calls, 2000 times, seed 0);
  * mean absolute difference between two calls of the same group and between two calls of different groups;
  * Spearman correlation of each value with capture order, and of capture order with the profile fields f1
    (throughput) and f3 (latency), since trace order could confound a time effect.
Outputs (results/audit/): collection_date_counts.csv, collection_date_icc.csv, collection_date_meta.json.
Usage: python 24_collection_date.py --manifest manifest.csv --cache <dir>
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

N_PERM = 2000
SHIFT = 1


def icc1(x, g):
    """One-way random-effects ICC(1) for unequal group sizes."""
    x, g = np.asarray(x, float), np.asarray(g)
    levels = np.unique(g)
    k, n = len(levels), len(x)
    if k < 2:
        return np.nan
    m = x.mean()
    ni = np.array([np.sum(g == l) for l in levels])
    mi = np.array([x[g == l].mean() for l in levels])
    ssb = np.sum(ni * (mi - m) ** 2)
    ssw = sum(np.sum((x[g == l] - x[g == l].mean()) ** 2) for l in levels)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - np.sum(ni ** 2) / n) / (k - 1)
    return float((msb - msw) / (msb + (n0 - 1) * msw)) if (msb + (n0 - 1) * msw) > 0 else np.nan


def pair_diffs(x, g):
    x, g = np.asarray(x, float), np.asarray(g)
    d = np.abs(x[:, None] - x[None, :])
    same = g[:, None] == g[None, :]
    iu = np.triu_indices(len(x), 1)
    s, dd = same[iu], d[iu]
    return (float(dd[s].mean()) if s.any() else np.nan, float(dd[~s].mean()) if (~s).any() else np.nan,
            int(s.sum()), int((~s).sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifest.csv")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results/audit")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    man["id_date"] = [re.match(r"^(\d{4}-\d{2}-\d{2})_", Path(p).parent.name).group(1) for p in man.net_csv]
    man["epoch"] = [int(re.search(r"-(\d{10})\.csv$", p).group(1)) for p in man.net_csv]
    utc = pd.to_datetime(man.epoch, unit="s", utc=True)
    man["utc_date"] = utc.dt.strftime("%Y-%m-%d")
    man["chicago_date"] = utc.dt.tz_convert("America/Chicago").dt.strftime("%Y-%m-%d")
    man["hour_block"] = ((man.epoch - man.groupby("app").epoch.transform("min")) // 3600).astype(int).astype(str)
    man["order"] = man.groupby("app").epoch.rank().astype(int)
    prof = [Path(p).parent.name.split("_")[2:] for p in man.net_csv]
    man["f1"], man["f3"] = [int(x[0]) for x in prof], [int(x[2]) for x in prof]
    GROUPINGS = ("id_date", "utc_date", "chicago_date", "hour_block")
    counts = pd.concat([man.groupby(["app", g]).size().rename("calls").reset_index().rename(columns={g: "group"})
                        .assign(grouping=g) for g in GROUPINGS])[["grouping", "app", "group", "calls"]]
    counts.to_csv(out / "collection_date_counts.csv", index=False)
    calls, fails = Q.load_all(man, a.cache, with_rtp=False, variant="down")
    info = man.set_index("call_id")
    rows = []
    for c in calls:
        fps = c.fps.copy()
        fps[:Q.PRIMARY.startup] = np.nan
        on, *_ = Q.detect_events(Q.shift_labels(c.fps, SHIFT))
        rows.append(dict(app=c.app, call_id=c.call_id, **info.loc[c.call_id, list(GROUPINGS) + ["order", "f1", "f3"]].to_dict(),
                         median_fps=float(np.nanmedian(fps)) if np.isfinite(fps).any() else np.nan, onsets=len(on)))
    D = pd.DataFrame(rows)
    rng = np.random.default_rng(0)
    res = []
    for app, g in D.groupby("app"):
      for grouping in GROUPINGS:
        for col in ("median_fps", "onsets"):
            h = g.dropna(subset=[col])
            x, gr = h[col].to_numpy(float), h[grouping].to_numpy()
            obs = icc1(x, gr)
            perm = np.array([icc1(x, rng.permutation(gr)) for _ in range(N_PERM)])
            within, across, n_w, n_a = pair_diffs(x, gr)
            res.append(dict(app=app, grouping=grouping, value=col, calls=len(h), groups=int(h[grouping].nunique()), icc1=obs,
                            perm_p=float((np.sum(perm >= obs) + 1) / (N_PERM + 1)) if np.isfinite(obs) else np.nan,
                            mean_abs_diff_same_group=within, mean_abs_diff_other_group=across,
                            pairs_same_group=n_w, pairs_other_group=n_a,
                            spearman_with_order=float(h[col].corr(h.order, method="spearman")),
                            spearman_order_f1=float(h.order.corr(h.f1, method="spearman")),
                            spearman_order_f3=float(h.order.corr(h.f3, method="spearman")),
                            per_group_means=json.dumps({d: round(float(v), 3) for d, v in h.groupby(grouping)[col].mean().items()})))
    R = pd.DataFrame(res)
    R.to_csv(out / "collection_date_icc.csv", index=False)
    (out / "collection_date_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), label_shift_s=SHIFT, permutations=N_PERM, permutation_seed=0, build_failures=fails,
        median_fps="counter_dt labels, seconds after the 10 s startup with a label")), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(counts.to_string(index=False))
    print(R.drop(columns="per_group_means").round(3).to_string(index=False))
    print(R[["app", "grouping", "value", "per_group_means"]].to_string(index=False))


if __name__ == "__main__":
    main()
