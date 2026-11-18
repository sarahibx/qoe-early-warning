"""U2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): equivalence test (TOST) for the RTP gain.

H3 = share warned >= 3 s with the RTP setting - with the IP/UDP setting (random forest, fa10, h = 1), paired
profile-level bootstrap of the five-draw mean (score stores; B = 2000, seed 12345). Margin 5 points; TOST at alpha =
0.05 per side: equivalent when the 90% percentile interval lies inside (-5, +5). Detectable gain = (z_0.975 + z_0.80)
x bootstrap SD of H3. Bootstrap TOST p = max(P*(H3 <= -5), P*(H3 >= +5)).

Usage (from v2/): python 65_rtp_equivalence.py   -> results/final/u2_rtp_equivalence.csv (+ _meta.json)
"""
import time

import numpy as np
import pandas as pd

import final_common as F

MARGIN = 0.05
Z = 1.959964 + 0.841621


def main():
    t0 = time.time()
    rows = []
    for app in ("meet", "teams"):
        base, ids = F.load_base(app)
        ids = sorted(ids)
        W = F.weights(len(ids))
        R = {s: F.five_draw([F.parts_for(F.load_store(app, s, r), base, "random_forest", 1, "fa10") for r in F.DRAWS],
                            ids, W)["share_ge3"] for s in ("ipudp", "rtp")}
        est = R["rtp"][0] - R["ipudp"][0]
        bs = R["rtp"][2] - R["ipudp"][2]
        lo90, hi90 = np.nanpercentile(bs, [5, 95])
        lo95, hi95 = np.nanpercentile(bs, [2.5, 97.5])
        sd = float(np.nanstd(bs, ddof=1))
        rows.append(dict(app=app, ipudp=R["ipudp"][0], rtp=R["rtp"][0], h3=est, ci90_lo=lo90, ci90_hi=hi90,
                         ci95_lo=lo95, ci95_hi=hi95, margin=MARGIN,
                         equivalent=bool(lo90 > -MARGIN and hi90 < MARGIN),
                         tost_p=float(max(np.nanmean(bs <= -MARGIN), np.nanmean(bs >= MARGIN))),
                         bootstrap_sd=sd, detectable_gain_80=Z * sd))
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "u2_rtp_equivalence.csv", index=False)
    F.write_meta(F.OUT / "u2_rtp_equivalence_meta.json", "U2", t0, dict(margin_points=100 * MARGIN, alpha_per_side=0.05,
                                                                         power=0.80))
    for _, r in T.iterrows():
        print(f"{r.app}: H3 {100 * r.h3:+.1f}, 90% CI [{100 * r.ci90_lo:+.1f}, {100 * r.ci90_hi:+.1f}], 95% CI "
              f"[{100 * r.ci95_lo:+.1f}, {100 * r.ci95_hi:+.1f}], equivalent within 5 pts: {r.equivalent} "
              f"(TOST p = {r.tost_p:.3f}); detectable gain (80% power) {100 * r.detectable_gain_80:.1f} pts")


if __name__ == "__main__":
    main()
