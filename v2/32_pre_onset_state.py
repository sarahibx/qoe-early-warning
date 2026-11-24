"""Exploratory analysis (PROTOCOL_V2.md section 9, step 6; not a pre-registered hypothesis): were warned onsets
already visibly under way when the alarm fired?

No model is trained: the credited alarm of every onset is read from the main-grid per-call results
(results/main/cv_in_lab_<app>_shift1_<rtpcalls|rtp>_draw<r>_parts.pkl). Received label, shift +1, RTP-eligible calls.

Definitions (fixed before any number of this analysis was seen):
  * baseline b of onset t = the onset rule's own baseline at t (median of the last 10 unflagged labelled seconds).
  * onset type: "gradual" if the received fps was already below 0.8 x b at some labelled second in [t-5, t-1]
    (more than 20% down within the 5 s before the onset), "abrupt" otherwise; "unknown" if [t-5, t-1] has no label.
    0.8 is the episode-recovery level of the onset rule; 5 s is the smallest gap that allows a delivered warning
    of >= 3 s (alarm row s <= t - 5).
  * alarm-time state of a credited alarm at row s: r = min fps over [s-2, s] / b; "already declining" if r < 0.8.
Reported per app, setting, method (fa10 rule, h = 1, five-draw mean): onsets per type, share warned >= 3 s per
type, and among warned (>= 3 s) onsets the share whose alarm fired when fps was already declining.
Webex (< 20 calls with an onset) is descriptive like everywhere else.

Usage (from v2/): python 32_pre_onset_state.py --manifest ../manifest.csv --cache <dir> [--dir results/main]
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

LOW = 0.8
PRE = 5
METHODS = ["random_forest", "telemetry_rf", "telemetry_rf_d0", "traffic_change"]


def onset_info(fps, bases, t):
    b = bases[t]
    pre = fps[max(0, t - PRE):t]
    if np.all(np.isnan(pre)):
        return b, "unknown", np.nan
    r = np.nanmin(pre) / b
    return b, ("gradual" if r < LOW else "abrupt"), r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--dir", default="results/main")
    ap.add_argument("--apps", nargs="+", default=["meet", "teams", "webex"])
    ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--rule", default="fa10")
    ap.add_argument("--h", type=int, default=1)
    a = ap.parse_args()
    D = Path(a.dir)
    Q.set_protocol(label="received", window="corrected", setting="ipudp")
    man = Q.read_manifest(a.manifest)
    rows = []
    for app in a.apps:
        m = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, _ = Q.load_all(m, a.cache, variant="down", setting="ipudp")
        lab = {}
        for c in calls:
            fps = Q.shift_labels(c.fps, 1)
            on, _, _, bases = Q.detect_events_ext(fps)
            lab[c.call_id] = (fps, on, bases)
        for setting, tag in (("ipudp", "rtpcalls"), ("rtp", "rtp")):
            for r in range(a.draws):
                d = pickle.load(open(D / f"cv_in_lab_{app}_shift1_{tag}_draw{r}_parts.pkl", "rb"))
                for meth in METHODS:
                    parts = d["parts"][a.rule][(meth, a.h)]
                    for cid, p in zip(d["order"], parts):
                        fps, on, bases = lab[cid]
                        assert list(map(int, p["onsets"])) == list(map(int, on)), cid
                        for t, lead in zip(on, p["onset_leads"]):
                            b, typ, r_pre = onset_info(fps, bases, int(t))
                            row = dict(app=app, setting=setting, draw=r, method=meth, call_id=cid, t=int(t),
                                       baseline=b, onset_type=typ, pre_min_ratio=r_pre, alarm_row=np.nan,
                                       delivered_s=np.nan, warned_ge3=False, alarm_ratio=np.nan)
                            if lead is not None:
                                s = int(t - lead)
                                w = fps[max(0, s - 2):s + 1]
                                row.update(alarm_row=s, delivered_s=lead - 1 - Q.PROCESSING_S,
                                           warned_ge3=(lead - 1 - Q.PROCESSING_S) >= 3,
                                           alarm_ratio=np.nanmin(w) / b if not np.all(np.isnan(w)) else np.nan)
                            rows.append(row)
    E = pd.DataFrame(rows)
    E["declining_at_alarm"] = E.alarm_ratio < LOW
    out = []
    for (app, setting, meth), g in E.groupby(["app", "setting", "method"], sort=False):
        per_draw = []
        for r, gd in g.groupby("draw"):
            x = dict(draw=r)
            for typ in ("abrupt", "gradual", "unknown"):
                gt = gd[gd.onset_type == typ]
                x[f"n_{typ}"] = len(gt)
                x[f"share_ge3_{typ}"] = gt.warned_ge3.mean() if len(gt) else np.nan
            w = gd[gd.warned_ge3]
            x["warned_ge3"] = len(w)
            x["share_ge3_all"] = gd.warned_ge3.mean()
            x["warned_ge3_declining_at_alarm"] = int(w.declining_at_alarm.sum())
            x["warned_ge3_gradual"] = int((w.onset_type == "gradual").sum())
            per_draw.append(x)
        P = pd.DataFrame(per_draw)
        res = dict(app=app, setting=setting, method=meth, descriptive=app == "webex")
        res.update(P.drop(columns="draw").mean().round(4).to_dict())
        out.append(res)
    S = pd.DataFrame(out)
    D.joinpath("pre_onset_state.csv").write_text(S.to_csv(index=False))
    E.to_csv(D / "pre_onset_state_onsets.csv", index=False)
    meta = Q.provenance(dict(args=vars(a), low=LOW, pre_window_s=PRE, methods=METHODS,
                             note="exploratory, not pre-registered; definitions fixed before results were seen"))
    (D / "pre_onset_state_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    pd.set_option("display.width", 250)
    print(S.to_string(index=False))


if __name__ == "__main__":
    main()
