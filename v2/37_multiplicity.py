"""Multiplicity correction and bounds for H2 and H3 (docs/NEXT_STEPS_PLAN.md, Tier 1 items 3 and 6; supplementary
to PROTOCOL_V2.md section 8, which tests each hypothesis once at the primary endpoint).

The primary tests (fa10, h = 1, share warned >= 3 s) are one per hypothesis and app and are not corrected. The
secondary comparisons (rules fa5 / fa10 / fa20 / valF1 x h = 1, 3, 5, share warned >= 3 s) are a family per
hypothesis:
  H2 family: random_forest - traffic_change, Meet and Teams, IP/UDP and RTP (48 comparisons);
  H3 family: random_forest RTP - IP/UDP, Meet and Teams (24 comparisons).
Two-sided bootstrap p-value of a paired difference d (draw-averaged bootstrap array, the arrays of
29_combine_settings.py): p = min(1, 2 min(P(d <= 0), P(d >= 0))), resolution 1 / B. Holm's step-down procedure is
applied within each family (family-wise error 0.05). Bounds: for H3, the upper end of each 95% CI is the largest
gain the data do not exclude; the table lists it next to the estimate.

Usage (from v2/): python 37_multiplicity.py -> results/main/multiplicity.csv
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
D = Path("results/main")
B = 1000
RULES = ("fa5", "fa10", "fa20", "valF1")
HS = (1, 3, 5)
TAG = {"ipudp": "rtpcalls", "rtp": "rtp"}


def share_ge3(pl, W):
    ev = np.array([p["events"] for p in pl], float)
    d3 = np.array([p["warned_dw3"] for p in pl], float)
    with np.errstate(all="ignore"):
        return (W @ d3) / (W @ ev)


def arrays(app, draws=5):
    """(setting, rule, method, h) -> (point per draw, draw-averaged bootstrap array)."""
    acc = {}
    for r in range(draws):
        for st, tag in TAG.items():
            res = pickle.load(open(D / f"cv_in_lab_{app}_shift1_{tag}_draw{r}_parts.pkl", "rb"))
            order = res["order"]
            srt = sorted(order)
            pos = {c: i for i, c in enumerate(order)}
            W = cv.boot_weights(srt, B)
            one = np.ones((1, len(srt)))
            for rule in RULES:
                for m in ("random_forest", "traffic_change"):
                    for h in HS:
                        pl = res["parts"][rule][(m, h)]
                        pl = [pl[pos[c]] for c in srt]
                        acc.setdefault((st, rule, m, h), []).append((float(share_ge3(pl, one)[0]), share_ge3(pl, W)))
    return {k: (np.mean([x[0] for x in v]), np.nanmean(np.stack([x[1] for x in v]), axis=0)) for k, v in acc.items()}


def pval(d):
    d = d[np.isfinite(d)]
    return min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0)))


def holm(p, alpha=0.05):
    p = np.asarray(p)
    o = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run = 0.0
    for i, j in enumerate(o):
        run = max(run, min(1.0, (m - i) * p[j]))
        adj[j] = run
    return adj, adj <= alpha


def main():
    rows = []
    for app in ("meet", "teams"):
        A = arrays(app)
        for rule in RULES:
            for h in HS:
                primary = rule == "fa10" and h == 1
                for st in ("ipudp", "rtp"):
                    pa, ba = A[(st, rule, "random_forest", h)]
                    pb, bb = A[(st, rule, "traffic_change", h)]
                    d = ba - bb
                    lo, hi = cv.ci(d)
                    rows.append(dict(family="H2", app=app, setting=st, rule=rule, h=h, primary=primary,
                                     estimate=pa - pb, lo=lo, hi=hi, p=pval(d)))
                pa, ba = A[("rtp", rule, "random_forest", h)]
                pb, bb = A[("ipudp", rule, "random_forest", h)]
                d = ba - bb
                lo, hi = cv.ci(d)
                rows.append(dict(family="H3", app=app, setting="rtp - ipudp", rule=rule, h=h, primary=primary,
                                 estimate=pa - pb, lo=lo, hi=hi, p=pval(d)))
    R = pd.DataFrame(rows)
    for fam in ("H2", "H3"):
        m = R.family == fam
        R.loc[m, "p_holm"], R.loc[m, "significant_holm"] = holm(R.loc[m, "p"].to_numpy())
    R["significant_uncorrected"] = R.p <= 0.05
    R.to_csv(D / "multiplicity.csv", index=False)
    (D / "multiplicity_meta.json").write_text(json.dumps(Q.provenance(dict(
        bootstrap=B, rules=RULES, horizons=HS, metric="share_ge3",
        families={f: int((R.family == f).sum()) for f in ("H2", "H3")})), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(R.round(3).to_string(index=False))
    for fam in ("H2", "H3"):
        S = R[R.family == fam]
        print(f"{fam}: {int(S.significant_uncorrected.sum())} of {len(S)} significant uncorrected, "
              f"{int(S.significant_holm.sum())} after Holm")
    S = R[R.family == "H3"]
    print("H3 largest gain not excluded (max CI upper end over all rules/horizons):",
          S.groupby("app").hi.max().round(3).to_dict())


if __name__ == "__main__":
    main()
