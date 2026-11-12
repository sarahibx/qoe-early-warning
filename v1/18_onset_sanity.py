"""Sanity check of the onsets produced by the corrected (framesDecoded-counter) labels.

Per in-lab call, on the inbound video track the fps parser uses:
  1. Old vs new: onsets from the original framesPerSecond series (its own times) and from the counter labels
     are matched within +-2 s of absolute time. "New" onsets are counter onsets with no old onset nearby;
     each call is marked by how many framesPerSecond samples are missing (span - samples + 1).
  2. Timing artefact: the counter fps divides by the AVERAGE sample spacing. The real spacing of sample k
     is recovered from the packet counter: dt_k = (packetsReceived_k - packetsReceived_{k-1}) /
     [packetsReceived/s]_k (webrtc-internals computes the rate with the true timestamps). fps is recomputed
     with dt_k and the onsets are detected again; an onset "survives" if one is found within +-1 s.
  3. Freeze / traffic consistency: share of onset seconds with zero frames decoded, and the downlink packet
     rate (corrected cache, same 1 Hz grid) in the onset second relative to the median of the 5 s before.
All at label shift 0 (absolute timing). Output: results/onset_sanity_percall.csv, results/onset_sanity.csv.

Usage: python 18_onset_sanity.py --manifest manifest.csv --cache <dir>
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q


def track(st_all):
    best = None
    for pc in st_all.values():
        if not isinstance(pc, dict):
            continue
        st = pc.get("stats", {})
        for key, s in st.items():
            if isinstance(s, dict) and s.get("statsType") == "inbound-rtp" and key.lower().endswith("-framespersecond"):
                tot = np.nansum(Q._vals(s["values"]))
                if best is None or tot > best[0]:
                    best = (tot, key.rsplit("-", 1)[0], st)
    return best


def ts(s):
    return pd.Timestamp(s["startTime"]).timestamp(), pd.Timestamp(s["endTime"]).timestamp()


def near(a, b, tol):
    return np.array([np.any(np.abs(np.asarray(b) - x) <= tol) for x in a], bool) if len(a) else np.array([], bool)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    calls, _ = Q.load_all(man, a.cache, variant="down", labels="counter")   # the mean-spacing labels under test
    X = {c.call_id: c for c in calls}
    rows, onset_rows = [], []
    for _, r in man.iterrows():
        if r["call_id"] not in X:
            continue
        c = X[r["call_id"]]
        d = json.loads(Path(r["label_path"]).read_text())
        b = track(d.get("PeerConnections", d))
        if b is None:
            continue
        _, tr, st = b
        fs, cd = st.get(tr + "-framesPerSecond"), st.get(tr + "-framesDecoded")
        pr, prs = st.get(tr + "-packetsReceived"), st.get(tr + "-[packetsReceived/s]")
        if not (fs and cd):
            continue
        # old labels on their own (interpolated) times
        f_old = Q._vals(fs["values"])
        s0, s1 = ts(fs)
        t_old = np.linspace(s0, s1, len(f_old))
        on_old = Q.detect_events(f_old)[0]
        missing = int(round((s1 - s0) - (len(f_old) - 1)))
        # new labels (counter, mean spacing) = the cached labels
        c0, c1 = ts(cd)
        f_new = c.fps
        n = len(f_new)
        t_new = np.linspace(c0, c1, n)
        on_new = Q.detect_events(f_new)[0]
        # counter fps with the real per-sample spacing
        f_dt = f_new.copy()
        if pr and prs and pr.get("startTime") == cd.get("startTime"):
            P, R = Q._vals(pr["values"]), Q._vals(prs["values"])
            C = Q._vals(cd["values"])
            if len(P) == len(C) == len(R) == n:
                dP = np.diff(P, prepend=np.nan)
                dt = np.where((R > 0) & (dP > 0), dP / np.where(R > 0, R, np.nan), np.nan)
                dt = np.where((dt > 0.3) & (dt < 3.0), dt, np.nan)            # implausible -> unknown
                dC = np.diff(C, prepend=np.nan)
                mean_dt = (c1 - c0) / (n - 1)
                f_dt = np.where(np.isnan(dt), dC / mean_dt, dC / dt)
                f_dt[f_dt < 0] = np.nan
        on_dt = Q.detect_events(f_dt)[0]
        is_new = ~near(t_new[on_new], t_old[on_old], 2.0) if len(on_new) else np.array([], bool)
        survives = near(on_new, on_dt, 1)
        pk = c.X["pkts"].to_numpy(float)
        for j, t in enumerate(on_new):
            pre = pk[max(0, t - 5):t]
            onset_rows.append(dict(app=c.app, call_id=c.call_id, t=int(t), new=bool(is_new[j]), survives_real_dt=bool(survives[j]),
                                   zero_frames=bool(f_new[t] == 0), call_missing_fps_samples=missing,
                                   pkt_ratio=float(pk[t] / np.median(pre)) if len(pre) and np.median(pre) > 0 else np.nan))
        rows.append(dict(app=c.app, call_id=c.call_id, onsets_old=len(on_old), onsets_new=len(on_new), onsets_real_dt=len(on_dt),
                         missing_fps_samples=missing))
    P_, O = pd.DataFrame(rows), pd.DataFrame(onset_rows)
    out = Path(a.out)
    O.to_csv(out / "onset_sanity_percall.csv", index=False)
    summ = []
    for app, g in O.groupby("app"):
        pc = P_[P_.app == app]
        nw = g[g.new]
        summ.append(dict(app=app, calls=len(pc), onsets_old_labels=int(pc.onsets_old.sum()), onsets_counter=len(g),
                         onsets_counter_real_dt=int(pc.onsets_real_dt.sum()),
                         counter_onsets_matching_an_old_onset=int((~g.new).sum()), new_onsets=len(nw),
                         new_in_calls_with_missing_fps_samples=int((nw.call_missing_fps_samples > 0).sum()),
                         survive_real_dt=int(g.survives_real_dt.sum()), new_survive_real_dt=int(nw.survives_real_dt.sum()),
                         onset_second_zero_frames=int(g.zero_frames.sum()), new_zero_frames=int(nw.zero_frames.sum()),
                         median_pkt_ratio_all=float(g.pkt_ratio.median()), median_pkt_ratio_new=float(nw.pkt_ratio.median()),
                         share_pkt_ratio_below_0_6=float((g.pkt_ratio < 0.6).mean())))
    S = pd.DataFrame(summ)
    S.to_csv(out / "onset_sanity.csv", index=False)
    pd.set_option("display.width", 250)
    print(S.T.to_string())


if __name__ == "__main__":
    main()
