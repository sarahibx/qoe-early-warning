"""RTP coverage audit, downlink only (facts for protocol v2; no eligibility cut-off is chosen here).

For every in-lab call, the downlink packets our IP/UDP pipeline keeps (qoe_common.load_packets with the hashed
client: has a time and a udp.length, involves the client, destination = client) are split by whether they carry a
VALID RTP header:
  * the packet's rtp.ssrc appears >= MIN_PKTS times among the call's kept downlink packets, and
  * within that SSRC, in time order and after unwrapping the 16-bit rtp.seq, >= MIN_STEP1 of consecutive packets
    advance by exactly 1.
(tshark decodes every UDP packet on ports 1024-49152 as RTP, so STUN/DTLS/other packets get a spurious ssrc; the
two conditions separate real RTP streams from those.)
Per call: share of kept downlink packets and of bytes (udp.length) with a valid RTP header; SSRCs seen and valid;
payload types of the valid SSRCs; the valid payload type with the largest mean packet size (likely video).
The kept-packet count is checked against load_packets for every call.

Outputs (results/audit/): rtp_coverage_downlink.csv (per call), rtp_coverage_summary.csv (per app),
rtp_payload_types.csv (per app and payload type), rtp_coverage_downlink.png (histograms), rtp_coverage_meta.json.
Usage: python 23_rtp_coverage.py --manifest manifest.csv
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import qoe_common as Q

MIN_PKTS, MIN_STEP1 = 50, 0.90
APPS = ("meet", "teams", "webex")
COLS = ["frame.time_epoch", "ip.src", "ip.dst", "udp.length", "rtp.ssrc", "rtp.seq", "rtp.p_type"]
# reference chart palette (light): surface, text primary / secondary, categorical slot 1
SURFACE, INK, INK2, SERIES = "#fcfcfb", "#0b0b0b", "#52514e", "#2a78d6"


def first(x):
    """tshark writes repeated fields comma-separated; keep the first."""
    s = x.astype(str).str.split(",").str[0]
    return s.where(~s.isin(["nan", ""]))


def audit_call(row):
    raw = pd.read_csv(row.net_csv, usecols=COLS)
    raw["frame.time_epoch"] = pd.to_numeric(raw["frame.time_epoch"], errors="coerce")
    raw["udp.length"] = pd.to_numeric(raw["udp.length"], errors="coerce")
    df = raw.dropna(subset=["frame.time_epoch", "udp.length"]).sort_values("frame.time_epoch", kind="stable")
    info = Q.identify_client(df["ip.src"], df["ip.dst"])
    cl = info["client_ip"]
    s, d = df["ip.src"].astype(str), df["ip.dst"].astype(str)
    dn = df[(d == cl) & (s != cl)].copy()
    pk, _ = Q.load_packets(row.net_csv, hashed_client=True)
    n_check = int(pk["down"].sum())
    dn["ssrc"] = first(dn["rtp.ssrc"])
    dn["seq"] = pd.to_numeric(first(dn["rtp.seq"]), errors="coerce")
    dn["pt"] = pd.to_numeric(first(dn["rtp.p_type"]), errors="coerce")
    valid_ssrc, ssrc_rows = set(), []
    for ss, g in dn.dropna(subset=["ssrc"]).groupby("ssrc"):
        q = g["seq"].dropna().to_numpy(np.int64)
        step = ((np.diff(q) + 32768) % 65536) - 32768 if len(q) > 1 else np.array([])
        frac1 = float(np.mean(step == 1)) if len(step) else 0.0
        ok = len(g) >= MIN_PKTS and frac1 >= MIN_STEP1
        if ok:
            valid_ssrc.add(ss)
        pt = g["pt"].mode()
        ssrc_rows.append(dict(ssrc=ss, n=len(g), frac_step1=frac1, valid=ok, pt=int(pt.iloc[0]) if len(pt) else -1,
                              mean_len=float(g["udp.length"].mean()), bytes=float(g["udp.length"].sum())))
    vmask = dn["ssrc"].isin(valid_ssrc)
    S = pd.DataFrame(ssrc_rows)
    out = dict(app=row.app, call_id=row.call_id, kept_down_pkts=len(dn), kept_down_pkts_load_packets=n_check,
               rtp_valid_pkt_share=float(vmask.mean()) if len(dn) else np.nan,
               rtp_valid_byte_share=float(dn.loc[vmask, "udp.length"].sum() / dn["udp.length"].sum()) if len(dn) else np.nan,
               any_ssrc_pkt_share=float(dn["ssrc"].notna().mean()) if len(dn) else np.nan,
               ssrcs_seen=int(len(S)), ssrcs_valid=int(S.valid.sum()) if len(S) else 0)
    if len(S) and S.valid.any():
        V = dn[vmask]
        by_pt = V.groupby("pt")["udp.length"].agg(["size", "mean", "sum"])
        out.update(valid_payload_types=" ".join(str(int(p)) for p in sorted(by_pt.index)),
                   largest_mean_size_pt=int(by_pt["mean"].idxmax()),
                   largest_mean_size_bytes=float(by_pt["mean"].max()),
                   largest_mean_size_pt_byte_share=float(by_pt.loc[by_pt["mean"].idxmax(), "sum"] / dn["udp.length"].sum()))
        pts = [dict(app=row.app, call_id=row.call_id, pt=int(p), pkts=int(r["size"]), mean_len=float(r["mean"]),
                    bytes=float(r["sum"]), ssrcs=int((S.valid & (S.pt == p)).sum())) for p, r in by_pt.iterrows()]
    else:
        pts = []
    return out, pts


def histogram(C, path):
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True, facecolor=SURFACE)
    lo = 0.5
    bins = np.linspace(lo, 1, 51)                   # 0.01-wide bins; calls below 0.5 go in the first bin
    for j, app in enumerate(APPS):
        g = C[C.app == app]
        for i, (col, what) in enumerate((("rtp_valid_pkt_share", "packets"), ("rtp_valid_byte_share", "bytes"))):
            ax = axes[i, j]
            ax.set_facecolor(SURFACE)
            x = g[col].dropna().to_numpy()
            ax.hist(np.clip(x, lo, 1), bins=bins, color=SERIES, edgecolor=SURFACE, linewidth=0.6)
            med, p10 = np.median(x), np.percentile(x, 10)
            for val, lab, ls in ((med, "median", "-"), (p10, "10th pct", "--")):
                ax.axvline(val, color=INK2, lw=1.2, ls=ls)
            below = int(np.sum(x < lo))
            ax.text(0.02, 0.95, f"median {med:.3f}\n10th pct {p10:.3f}\n{len(x)} calls\n{below} below {lo} (in first bin)",
                    transform=ax.transAxes,
                    va="top", ha="left", fontsize=8, color=INK)
            ax.set_title(f"{app}: share of kept downlink {what}", fontsize=9, color=INK)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            for sp in ("left", "bottom"):
                ax.spines[sp].set_color(INK2)
            ax.tick_params(colors=INK2, labelsize=8)
            ax.grid(axis="y", color="#e6e5e1", lw=0.6)
            ax.set_axisbelow(True)
            if j == 0:
                ax.set_ylabel("calls", fontsize=8, color=INK2)
            if i == 1:
                ax.set_xlabel("share with a valid RTP header", fontsize=8, color=INK2)
    fig.suptitle(f"Downlink RTP coverage per call (valid = SSRC with >= {MIN_PKTS} packets and >= "
                 f"{MIN_STEP1:.0%} sequence steps of exactly 1); solid = median, dashed = 10th percentile",
                 fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=170, facecolor=SURFACE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifest.csv")
    ap.add_argument("--out", default="results/audit")
    ap.add_argument("--plot-only", action="store_true", help="redraw the histogram from rtp_coverage_downlink.csv")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.plot_only:
        histogram(pd.read_csv(out / "rtp_coverage_downlink.csv"), out / "rtp_coverage_downlink.png")
        return
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    rows, ptrows, fails = [], [], []
    for i, r in man.iterrows():
        try:
            o, p = audit_call(r)
            rows.append(o)
            ptrows += p
        except Exception as e:
            fails.append(dict(call_id=r.call_id, error=f"{type(e).__name__}: {e}"[:200]))
        if i % 100 == 0:
            print(f"{i}/{len(man)}", flush=True)
    C = pd.DataFrame(rows)
    C.to_csv(out / "rtp_coverage_downlink.csv", index=False)
    P = pd.DataFrame(ptrows)
    summ = []
    for app, g in C.groupby("app"):
        summ.append(dict(app=app, calls=len(g), check_kept_matches_load_packets=int((g.kept_down_pkts == g.kept_down_pkts_load_packets).sum()),
                         pkt_share_median=g.rtp_valid_pkt_share.median(), pkt_share_p10=g.rtp_valid_pkt_share.quantile(0.1),
                         byte_share_median=g.rtp_valid_byte_share.median(), byte_share_p10=g.rtp_valid_byte_share.quantile(0.1),
                         calls_without_valid_rtp=int((g.ssrcs_valid == 0).sum()),
                         ssrcs_seen_median=g.ssrcs_seen.median(), ssrcs_seen_max=int(g.ssrcs_seen.max()),
                         ssrcs_valid_median=g.ssrcs_valid.median(), ssrcs_valid_min=int(g.ssrcs_valid.min()),
                         ssrcs_valid_max=int(g.ssrcs_valid.max()),
                         largest_mean_size_pt=" ".join(f"{int(k)}:{v}" for k, v in g.largest_mean_size_pt.dropna().astype(int).value_counts().items())))
    S = pd.DataFrame(summ)
    S.to_csv(out / "rtp_coverage_summary.csv", index=False)
    if len(P):
        PT = P.groupby(["app", "pt"]).agg(calls=("call_id", "nunique"), pkts=("pkts", "sum"), bytes=("bytes", "sum"),
                                         mean_len=("mean_len", "median"), ssrcs_per_call_median=("ssrcs", "median")).reset_index()
        PT["byte_share_of_valid"] = PT.bytes / PT.groupby("app").bytes.transform("sum")
        PT.to_csv(out / "rtp_payload_types.csv", index=False)
        pd.set_option("display.width", 220)
        print(PT.round(3).to_string(index=False))
    histogram(C, out / "rtp_coverage_downlink.png")
    (out / "rtp_coverage_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), min_pkts_per_ssrc=MIN_PKTS, min_share_step1=MIN_STEP1, failures=fails,
        packet_selection="qoe_common.load_packets(hashed_client=True), down = dst is client and src is not")),
        indent=2, default=str))
    print(S.round(3).to_string(index=False))
    print("failures:", len(fails), fails[:4])


if __name__ == "__main__":
    main()
