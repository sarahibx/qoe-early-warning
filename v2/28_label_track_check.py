"""Label track vs RTP stream on the calls where RTP frames completed far exceed the received label (task 6).

Mismatched calls: eligible --setting rtp calls whose frames completed (rows >= 10 s) total >= MISMATCH x the
received-label frames on the same rows (label shift +1), with >= 20 labelled rows. For each:
  1. The label track (qoe_common.label_track) and its SSRC (the stats series `<track>-ssrc`), compared with the
     video SSRCs seen in the packets (rtp_features.select_streams, whole call; hex -> decimal).
  2. Every other inbound-rtp VIDEO track in the dump (any peer connection): its framesReceived total, and whether
     it rises within +-SWITCH_S of a drop of the label track. Drops = onsets of the label series (primary event
     definition, label-track clock, no shift). "Rises" = the other track receives frames in [t - 2, t + 2] and its
     fps in [t, t + 2] exceeds its fps in [t - 3, t - 1]. Both on the stats clock (each track's own 1 Hz grid,
     absolute times).
  3. A call is a track switch if some other video track rises at >= 1 label drop, or, for calls without a
     drop, if another video track carries most of the call's received frames.
Decision rule (task 6): if most mismatched calls are track switches, the label becomes framesReceived summed over
all inbound video tracks; otherwise the label stays and the onsets in these calls are flagged
"label and network disagree" for the error analysis (results/onsets_label_network_disagree.csv).
Outputs: results/label_track_check.csv (per call), results/onsets_label_network_disagree.csv,
results/label_track_check_meta.json.
Usage (from v2/): python 28_label_track_check.py --manifest ../manifest.csv --cache <dir>
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

MISMATCH, SWITCH_S = 1.5, 2


def mismatched(cache_rtp: Path):
    out = []
    for f in sorted(cache_rtp.glob("*.pkl")):
        c = pickle.loads(f.read_bytes())
        if not c.meta.get("rtp_eligible"):
            continue
        fr = c.meta["rtp_raw"]["rtp_frames"].to_numpy(float)[Q.PRIMARY.startup:]
        fp = Q.shift_labels(c.fps, 1)[Q.PRIMARY.startup:]
        m = ~np.isnan(fp)
        if m.sum() < 20 or np.nansum(fp[m]) <= 0:
            continue
        ratio = fr[m].sum() / fp[m].sum()
        if ratio >= MISMATCH:
            out.append((c, ratio))
    return out


def video_tracks(label_path):
    d = json.loads(Path(label_path).read_text())
    pcs = d.get("PeerConnections", d)
    out = []
    for pid, pc in pcs.items():
        if not isinstance(pc, dict):
            continue
        st = pc.get("stats", {})
        for k, s in st.items():
            if not (isinstance(s, dict) and s.get("statsType") == "inbound-rtp" and k.endswith("-framesReceived")):
                continue
            tr = k.rsplit("-", 1)[0]
            kind = (st.get(f"{tr}-kind") or st.get(f"{tr}-mediaType") or {}).get("values")
            kind = json.loads(kind) if isinstance(kind, str) else kind
            if kind and "video" not in kind:
                continue
            ss = (st.get(f"{tr}-ssrc") or {}).get("values")
            ss = json.loads(ss) if isinstance(ss, str) else ss
            ssrcs = sorted({int(x) for x in (ss or []) if x not in (None, "")})
            try:
                g = Q.counter_fps_real_dt(st, tr, label_path, counter="framesReceived")
            except ValueError:
                g = None
            tot = float(np.nanmax(Q._vals(s["values"])) - np.nanmin(Q._vals(s["values"]))) if len(s["values"]) else 0.0
            out.append(dict(pc=pid, track=tr, ssrcs=ssrcs, frames_total=tot, grid=g))
    return out


def fps_at(g, t_abs, a, b):
    """mean fps of grid g over absolute seconds [t_abs + a, t_abs + b]; nan if none."""
    if g is None:
        return np.nan
    m = (g["t"] >= t_abs + a - 0.5) & (g["t"] <= t_abs + b + 0.5)
    v = g.loc[m, "fps"].to_numpy(float)
    return float(np.nanmean(v)) if np.isfinite(v).any() else np.nan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="../manifest.csv")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest).set_index("call_id")
    cache_rtp = Q.cache_dir_for(a.cache, "down", "received_dt", "rtp")
    rows, flags = [], []
    for c, ratio in mismatched(cache_rtp):
        r = man.loc[c.call_id]
        _, key, _, _ = Q.label_track(r.label_path)
        ltr = key.rsplit("-", 1)[0]
        tracks = video_tracks(r.label_path)
        lab = next((t for t in tracks if t["track"] == ltr), None)
        others = [t for t in tracks if t["track"] != ltr]
        pkt_video = sorted(int(s, 16) for s in c.meta["rtp_video_ssrc_ids"])
        pkt_valid = sorted(int(s, 16) for s in c.meta["rtp_valid_ssrc_ids"])
        lab_ssrc = lab["ssrcs"] if lab else []
        g = lab["grid"] if lab else None
        drops = []
        if g is not None:
            on = Q.detect_events_ext(g["fps"].to_numpy(float))[0]
            drops = [float(g["t"].iloc[int(t)]) for t in on]
        rises = 0
        for t in drops:
            hit = False
            for o in others:
                near = fps_at(o["grid"], t, -SWITCH_S, SWITCH_S)
                after, before = fps_at(o["grid"], t, 0, SWITCH_S), fps_at(o["grid"], t, -3, -1)
                if near > 0 and (np.isnan(before) or after > before):
                    hit = True
            rises += hit
        other_frames = sum(o["frames_total"] for o in others)
        lab_frames = lab["frames_total"] if lab else 0.0
        switch = rises > 0 if drops else other_frames > lab_frames
        on_rows = Q.detect_events_ext(Q.shift_labels(c.fps, 1))[0]
        onsets = len(on_rows)
        flags.extend(dict(app=c.app, call_id=c.call_id, onset_row=int(t), track_switch=bool(switch),
                          flag="label and network disagree" if not switch else "track switch")
                     for t in on_rows)
        rows.append(dict(app=c.app, call_id=c.call_id, rtp_frames_per_label_frame=ratio, label_track=ltr,
                         label_track_ssrc=" ".join(map(str, lab_ssrc)),
                         packet_video_ssrcs=" ".join(map(str, pkt_video)), packet_valid_ssrcs=" ".join(map(str, pkt_valid)),
                         label_ssrc_is_packet_video_ssrc=bool(set(lab_ssrc) & set(pkt_video)),
                         other_video_tracks=len(others), other_tracks_with_frames=sum(o["frames_total"] > 0 for o in others),
                         label_track_frames=lab_frames, other_tracks_frames=other_frames,
                         label_drops=len(drops), drops_with_other_track_rising=rises, track_switch=bool(switch),
                         onsets_received_label=onsets))
    D = pd.DataFrame(rows)
    out = Path(a.out)
    D.to_csv(out / "label_track_check.csv", index=False)
    # onsets (label shift +1 rows) in the mismatched calls, for the error analysis
    pd.DataFrame(flags, columns=["app", "call_id", "onset_row", "track_switch", "flag"]).to_csv(
        out / "onsets_label_network_disagree.csv", index=False)
    summ = dict(calls=len(D), track_switch=int(D.track_switch.sum()) if len(D) else 0,
                onsets_in_switch_calls=int(D[D.track_switch].onsets_received_label.sum()) if len(D) else 0,
                onsets_all=int(D.onsets_received_label.sum()) if len(D) else 0,
                label_ssrc_matches_packet_video=int(D.label_ssrc_is_packet_video_ssrc.sum()) if len(D) else 0,
                by_app=D.groupby("app").agg(calls=("call_id", "size"), switch=("track_switch", "sum"),
                                            onsets=("onsets_received_label", "sum")).to_dict("index") if len(D) else {})
    (out / "label_track_check_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), mismatch_ratio=MISMATCH, switch_window_s=SWITCH_S, **summ)), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(D.drop(columns=["call_id"]).round(2).to_string(index=False))
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()
