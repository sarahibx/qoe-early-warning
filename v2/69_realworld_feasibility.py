"""U6 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): feasibility of the vcaml real-world captures. No model is run.

Per capture (packet CSV paired with its webrtc-internals dump by 00_make_manifest.py): label grid length (received
frame rate, as the in-lab label), share of seconds without a label, whether the packet and label clocks are both epoch
times (needed to align rows), whether the client address can be identified, the packet coverage of the label grid,
the seconds left after the 10 s startup, and the onsets of the primary rule (label shift +1). An onset needs >= 5
non-degraded labelled seconds after the startup for its baseline and 2 degraded seconds, so it can occur from about
second 15 on; a warning >= 3 s ahead needs an alarm at row >= 10, so the earliest warnable onset is at second 15.

Usage (from v2/): python 69_realworld_feasibility.py --manifest <real-world manifest.csv>
Outputs: results/final/u6_realworld_feasibility.csv (per capture), u6_realworld_summary.csv (+ meta)
"""
import argparse
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q


def one(row):
    out = dict(call_id=row["call_id"], app=row["app"])
    try:
        lab = Q.load_labels(row["label_path"], "received_dt")
    except Exception as e:
        return dict(out, status=f"no label: {type(e).__name__}")
    try:
        pk, pm = Q.load_packets(row["net_csv"], None, hashed_client=True)
    except Exception as e:
        return dict(out, status=f"no packets: {type(e).__name__}")
    n = len(lab)
    fps = Q.shift_labels(lab["fps"].to_numpy(float), 1)
    aligned = bool(lab["t"].notna().all() and pm["time_is_epoch"])
    t0 = float(lab["t"].iloc[0]) if aligned else float(pk["time"].min())
    sec = np.floor(pk.loc[pk["down"], "time"].to_numpy() - t0).astype(int)
    covered = np.zeros(n, bool)
    covered[sec[(sec >= 0) & (sec < n)]] = True
    on, en, _, bases = Q.detect_events_ext(fps)
    return dict(out, status="ok", label_seconds=n, label_missing_share=float(np.isnan(fps).mean()),
                packet_span_s=float(pk["time"].max() - pk["time"].min()), packets=len(pk),
                clocks_aligned=aligned, client_identified=pm.get("direction") == "hashed-client",
                downlink_packet_share=float(pk["down"].mean()), seconds_with_downlink_packets=float(covered.mean()),
                seconds_after_startup=max(0, n - Q.PRIMARY.startup), median_fps=float(np.nanmedian(fps)),
                baseline_ge_10fps=bool(np.nanmax(bases) >= Q.PRIMARY.min_base_fps) if np.isfinite(bases).any() else False,
                onsets=len(on))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    t0 = time.time()
    man = Q.read_manifest(a.manifest)
    with ProcessPoolExecutor(a.workers) as ex:
        R = pd.DataFrame(list(ex.map(one, [r for _, r in man.iterrows()], chunksize=8)))
    R.to_csv(F.OUT / "u6_realworld_feasibility.csv", index=False)
    ok = R[R.status == "ok"]
    rows = []
    for app, g in list(ok.groupby("app")) + [("all", ok)]:
        L = g.label_seconds
        rows.append(dict(app=app, captures=int((R.app == app).sum()) if app != "all" else len(R), usable=len(g),
                         label_s_median=L.median(), label_s_p10=L.quantile(0.1), label_s_p90=L.quantile(0.9),
                         label_s_max=L.max(), share_ge_15s=(L >= 15).mean(), share_ge_20s=(L >= 20).mean(),
                         share_ge_30s=(L >= 30).mean(), clocks_aligned=g.clocks_aligned.mean(),
                         client_identified=g.client_identified.mean(),
                         seconds_with_downlink_packets_median=g.seconds_with_downlink_packets.median(),
                         label_missing_share_median=g.label_missing_share.median(),
                         baseline_ge_10fps=g.baseline_ge_10fps.mean(), captures_with_onset=int((g.onsets > 0).sum()),
                         onsets=int(g.onsets.sum()), monitored_hours=float(g.seconds_after_startup.sum() / 3600)))
    S = pd.DataFrame(rows)
    S.to_csv(F.OUT / "u6_realworld_summary.csv", index=False)
    F.write_meta(F.OUT / "u6_realworld_meta.json", "U6 feasibility", t0, dict(
        failures=R[R.status != "ok"].status.value_counts().to_dict()))
    pd.set_option("display.width", 250)
    print(R.status.value_counts().to_string())
    print(S.round(3).T.to_string())


if __name__ == "__main__":
    main()
