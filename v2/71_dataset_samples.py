"""W6 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 6): verify the fields of the two public candidate datasets on one
sample each, read from the remote archives with range requests (no full download).

Purdue VCA dataset (Cherian, Prasad, Fahmy, PAM 2026): archive listing (calls per application and scenario), one Meet
bandwidth-step call: per-packet CSV columns, per-second frame rate = distinct QR codes shown per second in qoe.csv.
Domino-IMC-Data (Yi et al., IMC 2025, CC BY 4.0): archive listings (wired, T-Mobile 15 MHz), one T-Mobile session:
WebRTC receiver statistics (header has one column fewer than the rows; realigned), per-second received frames from
the framesReceived counter, packet-join columns. The primary onset rule (label shift +1) is applied to both series.

Usage (from v2/): python 71_dataset_samples.py      Output: results/final/w6_dataset_samples.json
"""
import collections
import io
import json
import zipfile

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q
from remote_zip import CurlRangeFile

PURDUE = "https://www.cs.purdue.edu/homes/fahmy/datasets/VCAPurdue/pam2026.zip"
PURDUE_CALL = "pam2026/GoogleMeet/ChangeBandwidth/meetChangeBandwidth_2.5-0.5_16_53/"
DOMINO = "https://g-ef94ef.f0ad1.36fe.data.globus.org/10.34770/wrnz-fz39/616/data_webrtc/{}/data.zip"
DOMINO_SESSION = "data_exp0416/"


def archive(url):
    f = CurlRangeFile(url)
    return zipfile.ZipFile(io.BufferedReader(f, 1 << 20)), f.size


def onsets(fps):
    on, _, _, _ = Q.detect_events_ext(Q.shift_labels(np.asarray(fps, float), 1))
    return [int(s) for s in on]


def main():
    out = {}
    z, size = archive(PURDUE)
    names = [i.filename for i in z.infolist()]
    calls = [n.rsplit("/", 1)[0] for n in names if n.endswith("qoe.csv")]
    q = pd.read_csv(io.BytesIO(z.read(PURDUE_CALL + "qoe.csv")))
    p = pd.read_csv(io.BytesIO(z.read(PURDUE_CALL + "inbound_traffic_buffer_out.csv")))
    q = q[q.qr_code_data != -1]
    fps = q.groupby((q.timestamp // 1000).astype(int)).qr_code_data.nunique()
    out["purdue"] = dict(
        archive_bytes=size, calls=len(calls),
        calls_by_app=dict(collections.Counter(c.split("/")[1] for c in calls)),
        calls_by_scenario=dict(collections.Counter(c.split("/")[2] for c in calls)),
        sample=PURDUE_CALL, qoe_columns=list(q.columns), packet_columns=list(p.columns),
        packet_span_s=float(p.time.max() - p.time.min()), label_seconds=len(fps),
        fps_median=float(fps.median()), onsets=onsets(fps.to_numpy()))
    out["domino"] = {}
    for cell in ("Wired_Network", "T-Mobile_15MHz"):
        z, size = archive(DOMINO.format(cell))
        names = [i.filename for i in z.infolist()]
        out["domino"][cell] = dict(archive_bytes=size, sessions=len({n.split("/")[0] for n in names if "/" in n}),
                                   pcaps=sum(n.endswith(".pcap") for n in names))
    stats = next(n for n in names if n.startswith(DOMINO_SESSION) and n.endswith("-in-rtp-1.csv"))
    raw = z.read(stats)
    head = raw.split(b"\n", 1)[0].decode().strip().split(",")
    r = pd.read_csv(io.BytesIO(raw), header=None, skiprows=1, names=head + ["_extra"])
    v = r[r.kind == "video"]
    t = v.timestamp.astype(float)
    fr = v.assign(sec=((t - t.min()) // 1000).astype(int)).groupby("sec").frames_received.max().diff().iloc[1:]
    joined = next(n for n in names if n.startswith(DOMINO_SESSION) and n.endswith("join-pkts-down.csv"))
    with z.open(joined) as fh:
        jcols = fh.readline().decode().strip().split(",")
    out["domino"]["sample"] = dict(
        session=DOMINO_SESSION, stats_file=stats, stats_columns=head, stats_span_s=float((t.max() - t.min()) / 1000),
        stats_median_spacing_ms=float(np.median(np.diff(t))), received_fps_median=float(fr.median()),
        freezes=float(v.freeze_count.max()), onsets=onsets(fr.to_numpy()), packet_join_columns=jcols)
    (F.OUT / "w6_dataset_samples.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: {kk: vv for kk, vv in d.items() if "columns" not in kk} if isinstance(d, dict) else d
                      for k, d in out.items()}, indent=1, default=str))


if __name__ == "__main__":
    main()
