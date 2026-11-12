"""Generate SYNTHETIC calls to smoke-test the pipeline. Numbers from this data mean nothing.

Writes <out>/in_lab_data/<app>/call_XX.csv (packets), call_XX_labels.csv (per-second fps) and
<out>/manifest.csv. A weak, planted precursor (smaller frames + more jitter in the ~6 s before each
degradation) lets you check that the code *can* find a signal; --signal 0 removes it so you can
check that it does not invent one. Webex gets no RTP columns to exercise the availability check.

Usage: python make_synthetic.py --out synth --calls 20 [--signal 1.0]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

CLIENT, SERVER = "192.168.1.10", "142.250.80.14"


def make_call(rng, signal, with_rtp, t0):
    dur = int(rng.integers(150, 300))
    base = rng.uniform(24, 30)
    fps = np.clip(base + rng.normal(0, 0.8, dur), 5, 31)
    pre = np.zeros(dur)
    last_end = 25
    for _ in range(rng.poisson(1.6)):
        start = int(rng.integers(max(last_end + 15, 30), dur - 20)) if dur - 20 > max(last_end + 15, 30) else None
        if start is None:
            break
        length = int(rng.integers(3, 9))
        fps[start:start + length] = base * rng.uniform(0.2, 0.5) + rng.normal(0, 0.5, length)
        pre[max(0, start - 6):start] = 1.0
        last_end = start + length
    fps = np.clip(fps, 0, 31)

    rows_t, rows_len, rows_src, rows_dst, rows_ts, rows_seq, rows_mk = [], [], [], [], [], [], []
    seq, frame_id = int(rng.integers(0, 60000)), 0
    for s in range(dur):
        nfr = int(round(fps[s]))
        shrink = 1.0 - 0.28 * signal * pre[s]
        jitter = 0.0004 * (1 + 4 * signal * pre[s])
        times = np.sort(rng.uniform(0, 1, nfr))
        for ft in times:
            size = max(200, rng.lognormal(np.log(5500 * shrink), 0.25))
            npk = int(np.ceil(size / 1150))
            for i in range(npk):
                rows_t.append(t0 + s + ft + i * rng.exponential(jitter + 0.0003))
                rows_len.append(int(min(1200, size - i * 1150) if i == npk - 1 else 1200))
                rows_src.append(SERVER); rows_dst.append(CLIENT)
                rows_ts.append(frame_id * 3000); rows_seq.append(seq % 65536); seq += 1
                rows_mk.append(int(i == npk - 1))
            frame_id += 1
        for _ in range(30):                                  # small uplink packets
            rows_t.append(t0 + s + rng.uniform(0, 1)); rows_len.append(int(rng.integers(60, 200)))
            rows_src.append(CLIENT); rows_dst.append(SERVER)
            rows_ts.append(np.nan); rows_seq.append(np.nan); rows_mk.append(np.nan)
    pk = pd.DataFrame({"frame.time_epoch": rows_t, "frame.len": rows_len, "ip.src": rows_src, "ip.dst": rows_dst})
    if with_rtp:
        pk["rtp.timestamp"], pk["rtp.seq"], pk["rtp.marker"] = rows_ts, rows_seq, rows_mk
    pk = pk.sort_values("frame.time_epoch")
    lab = pd.DataFrame({"time": t0 + np.arange(dur), "fps": np.round(fps, 1)})
    return pk, lab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="synth")
    ap.add_argument("--calls", type=int, default=20, help="calls per app")
    ap.add_argument("--signal", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    root = Path(a.out)
    rows = []
    for app in ("meet", "teams", "webex"):
        d = root / "in_lab_data" / app
        d.mkdir(parents=True, exist_ok=True)
        for i in range(a.calls):
            pk, lab = make_call(rng, a.signal, with_rtp=(app != "webex"), t0=1.7e9 + 1000 * i + rng.uniform(0, 1))
            stem = f"call_{i:02d}"
            pk.to_csv(d / f"{stem}.csv", index=False)
            lab.to_csv(d / f"{stem}_labels.csv", index=False)
            rows.append(dict(call_id=f"{app}_{stem}", dataset="in_lab", app=app, group=f"{app}_{stem}",
                             net_csv=f"in_lab_data/{app}/{stem}.csv", label_path=f"in_lab_data/{app}/{stem}_labels.csv"))
    pd.DataFrame(rows).to_csv(root / "manifest.csv", index=False)
    print(f"wrote {len(rows)} synthetic calls under {root}/ (manifest.csv inside)")


if __name__ == "__main__":
    main()
