"""Forward sequence steps on the whole-call video SSRCs of eligible calls, by size band, and the losses the 200 ms
rule assigns to the second of each step (facts for the findings note; the 3000 threshold is not changed).
Usage (from v2/): python scratch/near_threshold_jumps.py <cache base>  -> scratch/near_threshold_jumps.csv
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
import qoe_common as Q  # noqa: E402
import rtp_features as RF  # noqa: E402

base = sys.argv[1]
man = Q.read_manifest("../manifest.csv").set_index("call_id")
rows = []
for f in sorted(Path(f"{base}_down_recv_rtp").glob("*.pkl")):
    c = pickle.loads(f.read_bytes())
    if not c.meta["rtp_eligible"]:
        continue
    r = man.loc[c.call_id]
    pk, _ = Q.load_packets(r.net_csv, hashed_client=True)
    dn = RF.downlink_rtp(pk)
    for ss in c.meta["rtp_video_ssrc_ids"]:
        g = dn[dn.ssrc == ss].dropna(subset=["seq"])
        sq = g.seq.to_numpy(np.int64)
        d = ((np.diff(sq) + 32768) % 65536) - 32768
        for band, lo, hi in (("101-1000", 101, 1000), ("1001-3000", 1001, 3000), (">3000", 3001, 32767)):
            k = (d >= lo) & (d <= hi)
            rows.append(dict(app=c.app, call_id=c.call_id, ssrc=ss, band=band, steps=int(k.sum()),
                             numbers_skipped=int((d[k] - 1).sum())))
D = pd.DataFrame(rows)
D.to_csv("scratch/near_threshold_jumps.csv", index=False)
S = D.groupby(["app", "band"]).agg(calls=("call_id", lambda x: x[D.loc[x.index, "steps"] > 0].nunique()),
                                    steps=("steps", "sum"), numbers_skipped=("numbers_skipped", "sum"))
print(S.to_string())
