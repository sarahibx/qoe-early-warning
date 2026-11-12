"""Task 7 fact: how many sequence discontinuities are "ping-pong" pairs -- an RFC backward restart (an old number
> 100 below the highest, e.g. a re-sent packet) followed by a jump straight back up to the old range (rate rule or
RFC forward). RFC 3550 A.1 would not restart on the first packet (probation: a jump counts only when the next
packet follows it); the task-6 rule as specified restarts at once, and is kept. Whole-call video SSRCs of the
eligible calls with any restart in the rebuilt cache, every packet in arrival order.
Usage (from v2/): python scratch/pingpong_check.py <cache base> -> scratch/pingpong_check.csv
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
    if not c.meta["rtp_eligible"] or c.meta["rtp_raw"]["rtp_restarts"].sum() == 0:
        continue
    pk, _ = Q.load_packets(man.loc[c.call_id].net_csv, hashed_client=True)
    dn = RF.downlink_rtp(pk)
    for ss in c.meta["rtp_video_ssrc_ids"]:
        q = dn[dn.ssrc == ss].dropna(subset=["seq"])
        seq = q["seq"].to_numpy(np.int64)
        e = RF.seq_events(seq, q["time"].to_numpy(float))
        # replay the epoch logic to label each restart and the highest number before it
        hi, kinds = int(seq[0]), []
        for i in range(1, len(seq)):
            d = ((int(seq[i]) - hi + 32768) % 65536) - 32768
            if d > RF.MAX_DROPOUT:
                kinds.append(("rfc_forward", hi, int(seq[i])))
                hi = int(seq[i])
            elif d < -RF.MAX_MISORDER:
                kinds.append(("rfc_backward", hi, int(seq[i])))
                hi = int(seq[i])
            elif d > RF.JUMP_MIN_STEP and any(np.isclose(e["discont"], q["time"].iloc[i])):
                kinds.append(("rate_rule", hi, int(seq[i])))
                hi = int(seq[i])
            else:
                hi = (hi + max(d, 0)) % 65536 if d > 0 else hi
        assert len(kinds) == len(e["restarts"]), (c.call_id, ss, len(kinds), len(e["restarts"]))
        for j, (k, before, after) in enumerate(kinds):
            back_up = False
            if k == "rfc_backward" and j + 1 < len(kinds):
                nk, nb, na = kinds[j + 1]
                back_up = nk in ("rate_rule", "rfc_forward") and abs(((na - before + 32768) % 65536) - 32768) <= 100
            rows.append(dict(app=c.app, call_id=c.call_id, ssrc=ss, kind=k, highest_before=before, new=after,
                             pingpong_start=back_up))
D = pd.DataFrame(rows)
D.to_csv("scratch/pingpong_check.csv", index=False)
pp = D[D.pingpong_start]
print(D.groupby(["app", "kind"]).size().unstack(fill_value=0).to_string())
print("ping-pong pairs (backward restart, then back up to within 100 of the old highest):")
print(pp.groupby("app").agg(pairs=("kind", "size"), calls=("call_id", "nunique")).to_string())
