"""Where the rate-rule jumps of scratch/jump_rule_jumps.csv fall: inside the label grid [t0, t0+n) or not, and
whether that SSRC is a video stream of the row under the causal selection (only then is it counted in
rtp_restarts). Compares with the per-call rtp_restarts sum of the rebuilt cache.
Usage (from v2/): python scratch/jump_rows_check.py <cache base> -> scratch/jump_rule_jumps_rows.csv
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
J = pd.read_csv("scratch/jump_rule_jumps.csv")
man = Q.read_manifest("../manifest.csv").set_index("call_id")
Q.set_protocol(label="received")
out = []
for cid, g in J.groupby("call_id"):
    c = pickle.loads((Path(f"{base}_down_recv_rtp") / f"in_lab__{cid}__rtp0.pkl").read_bytes())
    lab = Q.load_labels(man.loc[cid].label_path, Q.label_mode())
    t0, n = float(lab["t"].iloc[0]), len(lab)
    pk, _ = Q.load_packets(man.loc[cid].net_csv, hashed_client=True)
    sel = RF.causal_selection(RF.downlink_rtp(pk), t0, n)
    for r in g.itertuples():
        s = int(np.floor(r.time - t0))
        in_grid = 0 <= s < n
        out.append(dict(app=r.app, call_id=cid, ssrc=r.ssrc, step=r.step, discontinuity=r.discontinuity, row=s,
                        in_grid=in_grid, after_startup=in_grid and s >= RF.STARTUP_S,
                        selected=bool(in_grid and r.ssrc in sel[s]["video"]),
                        call_restarts_feature=float(c.meta["rtp_raw"]["rtp_restarts"].sum())))
D = pd.DataFrame(out)
D.to_csv("scratch/jump_rule_jumps_rows.csv", index=False)
d = D[D.discontinuity]
print(d.groupby("app").agg(jumps=("step", "size"), in_grid=("in_grid", "sum"), after_startup=("after_startup", "sum"),
                           selected=("selected", "sum")).to_string())
big = d[(d.app == "webex") & (d.step > 1000)]
print("webex 1001-3000:", len(big), "in grid", int(big.in_grid.sum()), "selected", int(big.selected.sum()),
      "row quantiles", big.row.quantile([0, .1, .5, .9, 1]).tolist())
