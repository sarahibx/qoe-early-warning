"""Decode the in-lab impairment-profile ids (folder name '<date>_<app>_f1_f2_f3_f4_f5_f6_f7') into columns.

The dataset ships no description of these fields, so this script (a) splits each id into its seven integer
fields, (b) measures per call what can be observed (mean and 95th-percentile downlink kbps, call length,
fraction of silent seconds, onsets), and (c) prints Spearman correlations and value ranges per field so
that the meaning of each field is inferred from evidence, not assumed. Output:
results/profiles_decoded.csv (one row per in-lab call) and results/profiles_fields.csv (field summary).

Usage: python 12_decode_profiles.py --manifest manifest.csv --cache <dir>
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--variant", choices=Q.VARIANTS, default="down")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    calls, _ = Q.load_all(man, a.cache, variant=a.variant)
    prof = {r["call_id"]: H.cv.group_key(r, "profile") for _, r in man.iterrows()}
    rows = []
    for c in calls:
        f = [int(x) for x in prof[c.call_id].split("_")]
        kbps = c.X["bytes"].to_numpy(float) * 8 / 1000
        up = c.X["up_bytes"].to_numpy(float) * 8 / 1000 if "up_bytes" in c.X else np.full(len(c.fps), np.nan)
        on, _, _ = Q.detect_events(c.fps)
        rows.append(dict(call_id=c.call_id, app=c.app, profile=prof[c.call_id], **{f"f{i + 1}": v for i, v in enumerate(f)},
                         n_sec=len(c.fps), down_kbps_mean=kbps.mean(), down_kbps_p95=np.percentile(kbps, 95),
                         up_kbps_mean=up.mean(), silent_frac=c.X["silent"].mean(),
                         iat_max_med=float(np.median(c.X["iat_max"])), fps_median=float(np.nanmedian(c.fps)),
                         onsets=len(on)))
    df = pd.DataFrame(rows)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(a.out) / "profiles_decoded.csv", index=False)
    obs = ["n_sec", "down_kbps_mean", "down_kbps_p95", "up_kbps_mean", "silent_frac", "iat_max_med", "fps_median", "onsets"]
    summ = []
    for i in range(1, 8):
        col = f"f{i}"
        r = dict(field=col, min=df[col].min(), median=df[col].median(), max=df[col].max(), n_unique=df[col].nunique(),
                 frac_zero=(df[col] == 0).mean())
        for o in obs:
            r[f"rho_{o}"] = df[[col, o]].corr(method="spearman").iloc[0, 1]
        summ.append(r)
    S = pd.DataFrame(summ)
    S.to_csv(Path(a.out) / "profiles_fields.csv", index=False)
    pd.set_option("display.width", 250)
    print(S.round(2).to_string(index=False))
    for i in range(1, 8):
        print(f"f{i} most common values:", df[f"f{i}"].value_counts().head(8).to_dict())
    print("per app f6 vs n_sec:", df.groupby("app")[["f6", "n_sec"]].median().to_dict())


if __name__ == "__main__":
    main()
