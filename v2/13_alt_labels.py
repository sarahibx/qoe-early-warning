"""Webex revival audit: count onsets defined on frameHeight and received bitrate instead of fps.

For each in-lab call the inbound video track is chosen exactly as the fps label parser does
(qoe_common._labels_from_webrtc_json: inbound-rtp series, largest total framesPerSecond); from that same
track we read framesPerSecond, frameHeight and [bytesReceived_in_bits/s]. The primary onset rule
(drop >= 40% vs the median of the last 10 non-degraded samples, >= 2 consecutive samples, first 10 s
skipped) is applied to each series. The minimum-baseline guard is per series: fps >= 10 (as in the main
definition), frameHeight >= 90 px, bitrate >= 50 kbps. Output: results/alt_labels_counts.csv (per app and
label) and results/alt_labels_percall.csv.

The fps row uses the current real-spacing counter fps by default, and frameHeight / bitrate are then placed
on the same 1 Hz grid by real sample time (--fps-source counter: superseded mean spacing; series: original).

Usage: python 13_alt_labels.py --manifest manifest.csv [--dataset in_lab] [--fps-source counter_dt|counter|series]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

FPS_SOURCE = "counter_dt"     # set by --fps-source
SERIES = {"fps": ("framespersecond", 10.0), "frame_height": ("frameheight", 90.0),
          "bitrate_kbps": ("[bytesreceived_in_bits/s]", 50.0)}


def read_track(path):
    d = json.loads(Path(path).read_text())
    pcs = d.get("PeerConnections", d)
    best = None
    for pc in pcs.values():
        if not isinstance(pc, dict):
            continue
        st = pc.get("stats", {})
        for key, s in st.items():
            if not (isinstance(s, dict) and s.get("statsType") == "inbound-rtp" and key.lower().endswith("-framespersecond")):
                continue
            v = Q._vals(s["values"])
            cand = (-np.nansum(v), key.rsplit("-", 1)[0], st)
            if best is None or cand[0] < best[0]:
                best = cand
    if best is None:
        return None
    _, track, st = best
    out = {}
    for name, (suffix, _) in SERIES.items():
        k = next((k for k in st if k.startswith(track + "-") and k.lower().endswith("-" + suffix)), None)
        out[name] = Q._vals(st[k]["values"]) if k else None
    if out["bitrate_kbps"] is not None:
        out["bitrate_kbps"] = out["bitrate_kbps"] / 1000.0
    if FPS_SOURCE == "counter_dt":
        # current label: framesDecoded / real sample spacing on the 1 Hz grid (qoe_common.counter_fps_real_dt);
        # frameHeight and bitrate are placed on the same grid by real sample time, so the +-3 s overlap is in seconds
        try:
            out["fps"] = Q.counter_fps_real_dt(st, track, path)["fps"].to_numpy(float)
        except ValueError:
            out["fps"] = None
        cd = st.get(track + "-framesDecoded")
        if out["fps"] is not None and cd:
            t0, t1 = pd.Timestamp(cd["startTime"]).timestamp(), pd.Timestamp(cd["endTime"]).timestamp()
            for name, (suffix, _) in SERIES.items():
                k = next((k for k in st if k.startswith(track + "-") and k.lower().endswith("-" + suffix)), None)
                if name == "fps" or out[name] is None or st[k].get("startTime") != cd["startTime"] \
                        or len(out[name]) != len(Q._vals(cd["values"])):
                    continue
                dt = Q.sample_spacing(st, track, len(out[name]), cd["startTime"])
                out[name] = Q.place_rate_on_grid(out[name], dt, t0, t1)
    elif FPS_SOURCE == "counter":
        # corrected label: fps from the framesDecoded counter (framesPerSecond has gaps; see qoe_common)
        k = next((k for k in st if k.startswith(track + "-") and k.lower().endswith("-framesdecoded")), None)
        if k and st[k].get("startTime") and st[k].get("endTime"):
            c = Q._vals(st[k]["values"])
            if len(c) >= 2:
                dt = (pd.Timestamp(st[k]["endTime"]).timestamp() - pd.Timestamp(st[k]["startTime"]).timestamp()) / (len(c) - 1)
                f = np.concatenate([[np.nan], np.diff(c) / dt])
                f[f < 0] = np.nan
                out["fps"] = f
        else:
            out["fps"] = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--out", default="results")
    ap.add_argument("--fps-source", choices=["counter_dt", "counter", "series"], default="counter_dt",
                    help="counter_dt: framesDecoded / real sample spacing on the 1 Hz grid (current); counter: mean "
                         "spacing (superseded); series: framesPerSecond (original)")
    a = ap.parse_args()
    global FPS_SOURCE
    FPS_SOURCE = a.fps_source
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == a.dataset].reset_index(drop=True)
    rows, fails = [], 0
    for _, r in man.iterrows():
        try:
            tr = read_track(r["label_path"])
        except Exception:
            tr = None
        if tr is None or tr.get("fps") is None:
            fails += 1
            continue
        row = dict(app=r["app"], call_id=r["call_id"], n_sec=len(tr["fps"]))
        ons = {}
        for name, (_, mb) in SERIES.items():
            x = tr[name]
            if x is None or len(x) == 0:
                row[f"{name}_onsets"] = np.nan
                continue
            ed = Q.EventDef(f"{name}: drop>=40%, 2s", min_base_fps=mb)
            on, _, _ = Q.detect_events(np.asarray(x, float), ed)
            ons[name] = on
            row[f"{name}_onsets"] = len(on)
        f = ons.get("fps", np.array([], int))
        for name in ("frame_height", "bitrate_kbps"):
            o = ons.get(name, np.array([], int))
            row[f"{name}_within3s_of_fps_onset"] = int(sum(np.any(np.abs(f - t) <= 3) for t in o))
        rows.append(row)
    df = pd.DataFrame(rows)
    out = Path(a.out)
    df.to_csv(out / "alt_labels_percall.csv", index=False)
    summ = []
    for app, g in df.groupby("app"):
        hrs = g.n_sec.sum() / 3600
        for name in SERIES:
            c = g[f"{name}_onsets"]
            s = dict(app=app, label=name, calls=len(g), calls_with_series=int(c.notna().sum()), hours=round(hrs, 2),
                     onsets=int(c.sum()), calls_with_onset=int((c > 0).sum()), onsets_per_hour=c.sum() / hrs)
            if name != "fps":
                s["onsets_within3s_of_an_fps_onset"] = int(g[f"{name}_within3s_of_fps_onset"].sum())
            summ.append(s)
        any_ = (g[[f"{n}_onsets" for n in SERIES]].fillna(0) > 0).any(axis=1)
        summ.append(dict(app=app, label="any of the three", calls=len(g), hours=round(hrs, 2),
                         calls_with_onset=int(any_.sum())))
    S = pd.DataFrame(summ)
    S.to_csv(out / "alt_labels_counts.csv", index=False)
    print(f"{fails} calls without a readable inbound video track (skipped)")
    pd.set_option("display.width", 220)
    print(S.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
