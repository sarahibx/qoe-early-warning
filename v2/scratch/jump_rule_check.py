"""Task 7 facts for the rate-based jump rule (no model; the rule is not tuned on these numbers).

Every forward sequence jump > 100 that is not an RFC 3550 restart, on the whole-call video SSRCs of the eligible
calls that have such a step (scratch/near_threshold_jumps.csv), as rtp_features.seq_events sees it: step, arrival
gap, the SSRC's packet rate over the 5 s before the gap, how many packets it could have sent in the gap
(rate x gap), and whether the rule (step > 2 x could_send) makes it a discontinuity. For comparison, the other
reading of "the previous 5 s" (window [t_i - 5, t_i), which overlaps the gap) is computed too.
Usage (from v2/): python scratch/jump_rule_check.py <cache base> -> scratch/jump_rule_jumps.csv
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
cache = Path(f"{base}_down_recv_rtp_task6")            # task-6 build: whole-call video SSRC ids per call
N = pd.read_csv("scratch/near_threshold_jumps.csv")
todo = sorted(N.loc[N.steps > 0, "call_id"].unique())
man = Q.read_manifest("../manifest.csv").set_index("call_id")
rows = []
for cid in todo:
    c = pickle.loads((cache / f"in_lab__{cid}__rtp0.pkl").read_bytes())
    pk, _ = Q.load_packets(man.loc[cid].net_csv, hashed_client=True)
    dn = RF.downlink_rtp(pk)
    for ss in c.meta["rtp_video_ssrc_ids"]:
        q = dn[dn.ssrc == ss].dropna(subset=["seq"])
        t = q["time"].to_numpy(float)
        e = RF.seq_events(q["seq"].to_numpy(np.int64), t)
        for j in e["jumps"]:
            i = int(np.searchsorted(t, j["time"], side="left"))
            alt = (i - np.searchsorted(t, j["time"] - RF.JUMP_RATE_WINDOW_S, side="left")) / RF.JUMP_RATE_WINDOW_S
            rows.append(dict(app=c.app, call_id=cid, ssrc=ss, second=float(j["time"] - c.meta.get("t0", np.nan)),
                             **j, rate_pps_alt_window=alt, discontinuity_alt_window=bool(
                                 j["step"] > RF.JUMP_RATE_FACTOR * alt * j["gap_s"])))
D = pd.DataFrame(rows)
D["band"] = pd.cut(D.step, [100, 1000, 3000], labels=["101-1000", "1001-3000"])
D["step_over_could"] = D.step / D.could_send.replace(0, np.nan)
D.to_csv("scratch/jump_rule_jumps.csv", index=False)
pd.set_option("display.width", 250)
for (app, band), g in D.groupby(["app", "band"], observed=True):
    print(f"\n{app} {band}: {len(g)} jumps in {g.call_id.nunique()} calls; discontinuity {int(g.discontinuity.sum())}"
          f" (alt window {int(g.discontinuity_alt_window.sum())}); numbers skipped {int((g.step - 1).sum())}, of which"
          f" in discontinuities {int((g.step - 1)[g.discontinuity].sum())}")
    print(g[["step", "gap_s", "rate_pps", "could_send", "step_over_could"]].describe(
        percentiles=[.1, .5, .9]).round(4).to_string())
