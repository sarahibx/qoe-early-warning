"""Identify the client in hashed packet captures, validate the direction, and calibrate the label offset.

Per in-lab call (UDP rows only, as in the feature code):
  * client = qoe_common.identify_client (address present in the most packets; when a relay is present in
    nearly as many, the candidate with more distinct peers). Logged: shares, peer counts, flags
    (client in < 95% of packets; tie-break could not separate candidates).
  * validation against the label: for the inbound video track the fps parser uses, the per-second
    [bytesReceived_in_bits/s] and [packetsReceived/s] series are correlated (Pearson) with downlink,
    uplink and combined bytes/s and packets/s, at lag 0 and at the best lag in -5..+5.
  * calibration: the lag L maximising corr(downlink bytes in bin k, label bitrate at sample k+L). L > 0 means
    the label is L samples late relative to the packets, i.e. the matching label shift is S = L.
Feature bin k = [t0+k, t0+k+1) with t0 = the label series' startTime, exactly as in qoe_common.build_calls.
Output: results/direction_check.csv, results/direction_check_summary.csv, results/label_offset_calibration.csv.

Usage: python 15_direction_check.py --manifest manifest.csv [--dataset in_lab] [--max-lag 5]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q


def track_series(path):
    """t0 and the per-second bitrate / packet-rate series of the inbound video track chosen like the fps parser."""
    d = json.loads(Path(path).read_text())
    pcs = d.get("PeerConnections", d)
    best = None
    for pc in pcs.values():
        if not isinstance(pc, dict):
            continue
        st = pc.get("stats", {})
        for key, s in st.items():
            if isinstance(s, dict) and s.get("statsType") == "inbound-rtp" and key.lower().endswith("-framespersecond"):
                tot = np.nansum(Q._vals(s["values"]))
                if best is None or tot > best[0]:
                    best = (tot, key.rsplit("-", 1)[0], st)
    if best is None:
        return None
    _, tr, st = best
    b, p = st.get(tr + "-[bytesReceived_in_bits/s]"), st.get(tr + "-[packetsReceived/s]")
    if not b or not b.get("startTime"):
        return None
    # rates placed on the 1 Hz grid by real sample time, exactly like the counter_dt labels
    t0, t1 = pd.Timestamp(b["startTime"]).timestamp(), pd.Timestamp(b["endTime"]).timestamp()
    bv = Q._vals(b["values"])
    dt = Q.sample_spacing(st, tr, len(bv), b["startTime"])
    out = dict(t0=t0, bitrate=Q.place_rate_on_grid(bv, dt, t0, t1))
    if p and p.get("startTime") == b.get("startTime"):
        out["pktrate"] = Q.place_rate_on_grid(Q._vals(p["values"]), dt, t0, t1)
    return out


def per_second(t, w, t0, n):
    sec = np.floor(t - t0).astype(int)
    ok = (sec >= 0) & (sec < n)
    return np.bincount(sec[ok], weights=w[ok], minlength=n)[:n]


def corr(x, y):
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 10 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return np.nan
    return float(np.corrcoef(x[m], y[m])[0, 1])


def lagged(x, y, L):
    """corr(x[k], y[k+L])."""
    n = len(x)
    if abs(L) >= n - 10:
        return np.nan
    return corr(x[max(-L, 0): n - max(L, 0)], y[max(L, 0): n - max(-L, 0)])


def best(x, y, maxlag):
    vals = {L: lagged(x, y, L) for L in range(-maxlag, maxlag + 1)}
    vals = {k: v for k, v in vals.items() if not np.isnan(v)}
    if not vals:
        return np.nan, np.nan
    L = max(vals, key=vals.get)
    return L, vals[L]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--max-lag", type=int, default=5)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == a.dataset].reset_index(drop=True)
    rows = []
    for i, r in man.iterrows():
        row = dict(app=r["app"], call_id=r["call_id"])
        try:
            df = pd.read_csv(r["net_csv"], usecols=["frame.time_epoch", "ip.src", "ip.dst", "udp.length"])
            df = df.dropna(subset=["udp.length", "frame.time_epoch"])
            if df.empty:
                raise ValueError("no UDP rows")
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"
            rows.append(row)
            continue
        info = Q.identify_client(df["ip.src"], df["ip.dst"])
        row.update({k: v for k, v in info.items() if k != "client_ip"}, udp_packets=len(df))
        c = info["client_ip"]
        src, dst = df["ip.src"].astype(str), df["ip.dst"].astype(str)
        down = ((dst == c) & (src != c)).to_numpy()
        up = ((src == c) & (dst != c)).to_numpy()
        comb = down | up
        ln = df["udp.length"].to_numpy(float)
        row.update(down_byte_share=ln[down].sum() / ln[comb].sum(), down_pkt_share=down.sum() / comb.sum())
        try:
            lab = track_series(r["label_path"])
        except Exception:
            lab = None
        if lab is not None:
            n = len(lab["bitrate"])
            t = df["frame.time_epoch"].to_numpy(float)
            one = np.ones(len(t))
            for unit, w, ref in (("bytes", ln * 8, lab["bitrate"]), ("pkts", one, lab.get("pktrate"))):
                if ref is None:
                    continue
                for k, m in (("down", down), ("up", up), ("combined", comb)):
                    x = per_second(t[m], w[m], lab["t0"], n)
                    row[f"r_{unit}_{k}"] = lagged(x, ref, 0)
                    L, rb = best(x, ref, a.max_lag)
                    row[f"r_{unit}_{k}_best"] = rb
                    if k == "down":
                        row[f"lag_{unit}_down"] = L
            row["label_seconds"] = n
        rows.append(row)
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(man)}", flush=True)
    d = pd.DataFrame(rows)
    out = Path(a.out)
    d.to_csv(out / "direction_check.csv", index=False)
    summ, cal = [], []
    for app, g in d.groupby("app"):
        ok = g[g["error"].isna()] if "error" in g else g
        s = dict(app=app, calls=len(g), errors=len(g) - len(ok), client_share_median=ok.client_share.median(),
                 client_share_min=ok.client_share.min(), flagged_low=int(ok.client_flag_low.sum()),
                 flagged_tie=int(ok.client_flag_tie.sum()), relay_present=int((ok.n_candidates > 1).sum()),
                 down_byte_share_median=ok.down_byte_share.median(), down_pkt_share_median=ok.down_pkt_share.median(),
                 calls_with_label=int(ok.r_bytes_down.notna().sum()))
        for unit in ("bytes", "pkts"):
            for k in ("down", "up", "combined"):
                s[f"median_r_{unit}_{k}"] = ok[f"r_{unit}_{k}"].median()
                s[f"median_r_{unit}_{k}_best"] = ok[f"r_{unit}_{k}_best"].median()
            s[f"calls_{unit}_down_gt_up_best"] = int((ok[f"r_{unit}_down_best"] > ok[f"r_{unit}_up_best"]).sum())
            s[f"calls_{unit}_down_gt_combined_best"] = int((ok[f"r_{unit}_down_best"] > ok[f"r_{unit}_combined_best"]).sum())
        summ.append(s)
        for unit in ("bytes", "pkts"):
            L = ok[f"lag_{unit}_down"].dropna()
            vc = L.value_counts().sort_index()
            cal.append(dict(app=app, series=unit, calls=len(L), median_offset=L.median(), mode_offset=vc.idxmax(),
                            share_at_mode=vc.max() / len(L), share_within_1_of_mode=(abs(L - vc.idxmax()) <= 1).mean(),
                            q25=L.quantile(0.25), q75=L.quantile(0.75),
                            distribution=json.dumps({int(k): int(v) for k, v in vc.items()})))
    S, C = pd.DataFrame(summ), pd.DataFrame(cal)
    S.to_csv(out / "direction_check_summary.csv", index=False)
    C.to_csv(out / "label_offset_calibration.csv", index=False)
    pd.set_option("display.width", 250)
    print(S.round(3).T.to_string())
    print(C.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
