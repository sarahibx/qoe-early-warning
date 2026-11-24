"""R7 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: is the false-alarm rate inflated by the 10 fps baseline floor?

Re-scoring only: the stored main-grid scores and their fa10 thresholds (chosen on validation with the original labels)
are scored against onsets detected with the baseline floor lowered to 5 fps (primary alternative) or removed
(secondary); episodes and masks follow the new onsets. h = 1. Random forest IP/UDP and RTP, traffic rule, random;
Meet and Teams; five draws, profile-level bootstrap (B = 2000). Former false alarms that now credit an onset are counted.

Usage (from v2/): python 55_baseline_floor.py   -> results/final/r7_baseline_floor.csv (+ _meta.json)
"""
import time
from dataclasses import replace

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
FLOORS = {"original (10 fps)": 10.0, "floor 5 fps": 5.0, "no floor": 0.0}
METHODS = {("ipudp", "random_forest"): "network model, IP/UDP", ("rtp", "random_forest"): "network model, IP/UDP + RTP",
           ("ipudp", "traffic_change"): "traffic-change rule", ("ipudp", "random"): "random alarms"}


def labels(base, ids, floor):
    ed = replace(Q.PRIMARY, min_base_fps=floor)
    on, val = {}, {}
    for c in ids:
        fps = base[c]["fps"]
        o, e, _, b = Q.detect_events_ext(fps, ed)
        on[c], val[c] = o, Q.valid_mask_recover(fps, o, e, b)
    return on, val


def credited_rows(P):
    return {c: {t - l for t, l in zip(p["onsets"], p["onset_leads"]) if l is not None} for c, p in P.items()}


def main():
    t0 = time.time()
    rows = []
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        lab = {k: labels(base, ids, f) for k, f in FLOORS.items()}
        assert all(np.array_equal(lab["original (10 fps)"][0][c], base[c]["on"]) for c in ids)
        stores = {s: [F.load_store(app, s, r) for r in F.DRAWS] for s in ("ipudp", "rtp")}
        for (s, m), name in METHODS.items():
            res, P_by = {}, {}
            for key, (on, val) in lab.items():
                P_by[key] = [F.parts_for(st, base, m, 1, "fa10", on, val) for st in stores[s]]
                res[key] = F.five_draw(P_by[key], ids, W)
            for key in FLOORS:
                r = dict(app=app, setting=s, method=m, label=name, definition=key,
                         onsets=int(sum(len(lab[key][0][c]) for c in ids)),
                         calls_with_onset=int(sum(len(lab[key][0][c]) > 0 for c in ids)))
                for k in ("share_ge3", "recall", "fa_per_hour"):
                    lo, hi = F.ci(res[key][k][2])
                    r.update({k: res[key][k][0], f"{k}_lo": lo, f"{k}_hi": hi})
                if key != "original (10 fps)":
                    for k in ("share_ge3", "fa_per_hour"):
                        d = res[key][k][2] - res["original (10 fps)"][k][2]
                        lo, hi = F.ci(d)
                        r.update({f"{k}_minus_original": res[key][k][0] - res["original (10 fps)"][k][0],
                                  f"{k}_minus_original_lo": lo, f"{k}_minus_original_hi": hi})
                    # former false alarms (unmatched, unmasked under the original labels) that now credit an onset
                    fa_before, now_hit = 0, 0
                    on0, v0 = lab["original (10 fps)"]
                    for P0, P1 in zip(P_by["original (10 fps)"], P_by[key]):
                        c0, c1 = credited_rows(P0), credited_rows(P1)
                        for c in ids:
                            fa = {a for a in P0[c]["alarm_times"] if a not in c0[c] and v0[c][a]}
                            fa_before += len(fa)
                            now_hit += len(fa & c1[c])
                    r.update(former_fa_per_draw=fa_before / 5, former_fa_now_warning_per_draw=now_hit / 5,
                             former_fa_now_warning_share=now_hit / fa_before if fa_before else np.nan)
                rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "r7_baseline_floor.csv", index=False)
    F.write_meta(F.OUT / "r7_baseline_floor_meta.json", "R7", t0, dict(floors=FLOORS))
    pd.set_option("display.width", 260)
    k = T.copy()
    for c in [c for c in T.columns if c.startswith(("share_ge3", "recall")) or c == "former_fa_now_warning_share"]:
        k[c] = (100 * k[c]).round(1)
    print(k.drop(columns=["label"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
