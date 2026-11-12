"""Why does the traffic rule (score = clip(1 - bytes_rel10, 0, 1)) have ~0 recall at low false-alarm rates?

Checks (in-lab, h = 1, recovery mask, same valid seconds as 05_cv_eval.py):
  * ties: number of distinct score values, and how many valid seconds sit at exactly 0 or exactly 1;
  * the pooled recall / false-alarm curve at the top score quantiles;
  * where the 40 highest-scoring valid seconds are: followed by an onset within 1..10 s, or in calls
    with no onset at all.
Writes results/traffic_rule_diag.csv (curve) and results/traffic_rule_diag_summary.json.

Usage: python 14_traffic_rule_diag.py --manifest manifest.csv --cache <dir>
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results")
    Q.add_variant_args(ap)
    ap.add_argument("--shift-meet", type=int, default=None, help="overrides --label-shift for Meet")
    ap.add_argument("--shift-teams", type=int, default=None, help="overrides --label-shift for Teams")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    rows, summ = [], {}
    for app in ("meet", "teams", "webex"):
        m = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, _ = Q.load_all(m, a.cache, variant=a.variant)
        S = {"meet": a.shift_meet, "teams": a.shift_teams}.get(app)
        S = a.label_shift if S is None else S
        d = []
        for c in calls:
            fps = Q.shift_labels(c.fps, S)
            on, en, _, bs = Q.detect_events_ext(fps)
            v = Q.valid_mask_recover(fps, on, en, bs)
            d.append((np.clip(1 - c.X["bytes_rel10"].to_numpy(float), 0, 1), v, on))
        allv = np.concatenate([s[v] for s, v, _ in d])
        hrs = len(allv) / 3600
        for q in (0.9995, 0.999, 0.998, 0.995, 0.99, 0.98, 0.97, 0.95, 0.9):
            t = float(np.quantile(allv, q))
            g = Q.aggregate([Q.score_call(Q.alarm_list(s, t), o, v, 1) for s, v, o in d])
            rows.append(dict(app=app, quantile=q, threshold=t, alarms=g["warned"] + g["false_alarms"] + g["deg_alarms"],
                             deg_alarms=g["deg_alarms"], warned=g["warned"],
                             onsets=g["events"], fa_per_hour=g["fa_per_hour"]))
        top = sorted(((s[t], i, t) for i, (s, v, _) in enumerate(d) for t in np.flatnonzero(v)), key=lambda r: -r[0])[:40]
        summ[app] = dict(
            valid_seconds=int(len(allv)), valid_hours=round(hrs, 2), distinct_scores=int(len(np.unique(allv))),
            seconds_at_0=int((allv == 0).sum()), seconds_at_1=int((allv == 1).sum()), max_score=float(allv.max()),
            top40_followed_by_onset_1_10s=int(sum(np.any((d[i][2] - t >= 1) & (d[i][2] - t <= 10)) for _, i, t in top)),
            top40_in_calls_without_onset=int(sum(len(d[i][2]) == 0 for _, i, t in top)),
            top40_distinct_calls=len({i for _, i, _ in top}))
    out = Path(a.out)
    pd.DataFrame(rows).to_csv(out / "traffic_rule_diag.csv", index=False)
    (out / "traffic_rule_diag_summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps(summ, indent=2))
    print(pd.DataFrame(rows).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
