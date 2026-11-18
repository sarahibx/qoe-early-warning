"""U3 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): what an operator would see at the primary operating point.

Random forest, IP/UDP, h = 1, fa10 (score store), and random alarms at the same rule, Meet and Teams, five draws.
Episode of an onset = seconds from the onset until fps exceeds 0.8 x the onset baseline (the mask's episode); length L
(truncated at the call end, flagged); depth = 1 - min fps in the episode / baseline.
  (a) share of degraded seconds (sum of L) in episodes warned >= 3 s ahead
  (b) share >= 3 s for the longest third and the deepest third of onsets (>= the 2/3 quantile within the app)
  (c) cumulative share of onsets warned with a delivered warning >= x s, x = 0..10, model and random alarms
  (d) precision = warned / (warned + false alarms)
Profile-level bootstrap (= call-level within an application), B = 2000, seed 12345, five-draw mean in every replicate.

Usage (from v2/): python 66_operator_view.py
Outputs: results/final/u3_operator_view.csv, u3_lead_cdf.csv, u3_onsets.csv (+ meta); figure fig8 in 59_figures.py
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
XS = np.arange(0, 11)


def episodes(d):
    """(L, truncated, depth) per onset of one call, onsets sorted."""
    fps, n = d["fps"], d["n"]
    out = []
    for a, b in sorted(zip(d["on"], d["en"])):
        u, thr = int(b), Q.RECOVER_FRAC * d["bases"][a]
        while u + 1 < n and not np.isnan(fps[u + 1]) and fps[u + 1] <= thr:
            u += 1
        truncated = u + 1 >= n or np.isnan(fps[u + 1])      # ended at the call end or a missing label, not recovery
        out.append((u - a + 1, bool(truncated), 1.0 - np.nanmin(fps[a:u + 1]) / d["bases"][a]))
    return out


def delivered(p):
    """Delivered warning per onset (NaN if not warned), onsets sorted as in base."""
    return np.array([np.nan if x is None else x - 1 - Q.PROCESSING_S for x in p["onset_leads"]], float)


def ratio(num_draws, den, W):
    """num_draws: list over draws of per-call numerators; den: per-call denominators. Five-draw mean point and
    bootstrap array."""
    one = np.ones(len(den))
    with np.errstate(all="ignore"):
        pt = np.mean([num @ one / (den @ one) for num in num_draws])
        bs = np.nanmean(np.stack([(W @ num) / (W @ den) for num in num_draws]), axis=0)
    return float(pt), bs


def main():
    t0 = time.time()
    rows, cdf, onset_rows = [], [], []
    for app in APPS:
        base, ids = F.load_base(app)
        ids = sorted(ids)
        W = F.weights(len(ids))
        ep = {c: episodes(base[c]) for c in ids}
        L = np.array([e[0] for c in ids for e in ep[c]], float)
        dep = np.array([e[2] for c in ids for e in ep[c]], float)
        qL, qD = np.quantile(L, 2 / 3), np.quantile(dep, 2 / 3)
        for c in ids:
            for (t, (l, tr, dp)) in zip(sorted(base[c]["on"]), ep[c]):
                onset_rows.append(dict(app=app, call_id=c, t=int(t), length_s=l, truncated=tr, depth=dp,
                                       longest_third=l >= qL, deepest_third=dp >= qD))
        meth = {}
        for m in ("random_forest", "random"):
            meth[m] = [F.parts_for(F.load_store(app, draw=r), base, m, 1, "fa10") for r in F.DRAWS]
        dw = {m: [{c: delivered(P[c]) for c in ids} for P in meth[m]] for m in meth}
        sel = {"all onsets": lambda c: np.ones(len(ep[c]), bool),
               "longest third": lambda c: np.array([e[0] >= qL for e in ep[c]], bool),
               "deepest third": lambda c: np.array([e[2] >= qD for e in ep[c]], bool),
               "other two thirds (length)": lambda c: np.array([e[0] < qL for e in ep[c]], bool),
               "other two thirds (depth)": lambda c: np.array([e[2] < qD for e in ep[c]], bool)}
        for m in meth:
            for name, f in sel.items():
                den = np.array([f(c).sum() for c in ids], float)
                num = [np.array([np.sum((dw[m][r][c] >= 3) & f(c)) for c in ids], float) for r in F.DRAWS]
                pt, bs = ratio(num, den, W)
                lo, hi = F.ci(bs)
                rows.append(dict(app=app, method=m, quantity=f"share >= 3 s: {name}", onsets=int(den.sum()),
                                 estimate=pt, lo=lo, hi=hi))
            Ls = {c: np.array([e[0] for e in ep[c]], float) for c in ids}
            den = np.array([Ls[c].sum() for c in ids])
            num = [np.array([Ls[c][dw[m][r][c] >= 3].sum() for c in ids]) for r in F.DRAWS]
            pt, bs = ratio(num, den, W)
            lo, hi = F.ci(bs)
            rows.append(dict(app=app, method=m, quantity="degraded seconds in episodes warned >= 3 s",
                             onsets=int(sum(len(ep[c]) for c in ids)), estimate=pt, lo=lo, hi=hi))
            fd = F.five_draw(meth[m], ids, W)
            lo, hi = F.ci(fd["precision"][2])
            rows.append(dict(app=app, method=m, quantity="precision", onsets=int(sum(len(ep[c]) for c in ids)),
                             estimate=fd["precision"][0], lo=lo, hi=hi))
            den = np.array([len(ep[c]) for c in ids], float)
            for x in XS:
                num = [np.array([np.sum(dw[m][r][c] >= x) for c in ids], float) for r in F.DRAWS]
                pt, bs = ratio(num, den, W)
                lo, hi = F.ci(bs)
                cdf.append(dict(app=app, method=m, warning_s=int(x), share=pt, lo=lo, hi=hi))
        rows.append(dict(app=app, method="", quantity="onset episode length: median s (2/3 quantile)",
                         onsets=len(L), estimate=float(np.median(L)), lo=np.nan, hi=float(qL)))
        rows.append(dict(app=app, method="", quantity="onset depth: median (2/3 quantile)", onsets=len(L),
                         estimate=float(np.median(dep)), lo=np.nan, hi=float(qD)))
    T, C, O = pd.DataFrame(rows), pd.DataFrame(cdf), pd.DataFrame(onset_rows)
    T.to_csv(F.OUT / "u3_operator_view.csv", index=False)
    C.to_csv(F.OUT / "u3_lead_cdf.csv", index=False)
    O.to_csv(F.OUT / "u3_onsets.csv", index=False)
    F.write_meta(F.OUT / "u3_operator_view_meta.json", "U3", t0, dict(
        truncated_share=O.groupby("app").truncated.mean().to_dict()))
    pd.set_option("display.width", 200)
    print(T.assign(estimate=T.estimate.round(3), lo=T.lo.round(3), hi=T.hi.round(3)).to_string(index=False))
    print("episodes truncated at the call end:", O.groupby("app").truncated.mean().round(3).to_dict())
    print(C.pivot_table(index="warning_s", columns=["app", "method"], values="share").round(3).to_string())


if __name__ == "__main__":
    main()
