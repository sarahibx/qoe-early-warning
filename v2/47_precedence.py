"""T5 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: per-onset precedence of traffic over the frame rate (H1 strengthening).

Per call, normal range of a series = [5th, 95th] percentile of its H1 control rows (after the startup, labelled, >= 5 s
from every episode second; >= 5 rows). Series: byte rate ('bytes'), inter-arrival std ('iat_std'), received fps. A row
is out of range if outside that interval (same two-sided rule for every series).
Sustained departure: k_x = consecutive out-of-range rows immediately before the onset (t - 1, t - 2, ..., at most 10);
a row before the startup, inside an earlier episode or (fps) without a label ends the run. Lead = k_f - k_fps.
First-exit (secondary): first out-of-range row in [t - 10, t - 1] (none -> t); lead = exit_fps - exit_f.
Statistics per app and feature: mean / median lead, shares lead > 0 / < 0 / = 0, and P(lead > 0) - P(lead < 0), with
profile-level bootstrap CIs (B = 2000; one profile = one call, the onsets of a call resampled together); Holm over the
four primary tests (bytes, iat_std x Meet, Teams), using bootstrap p-values (2 x the smaller tail share at 0).

Usage (from v2/): python 47_precedence.py
Outputs: results/final/t5_precedence.csv, t5_precedence_onsets.csv, _meta.json
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
GAP, MIN_CTRL, MAXK = 5, 5, 10
FEATURES = ("bytes", "iat_std")


def call_onsets(c, d):
    fps, on, en, bs = d["fps"], d["on"], d["en"], d["bases"]
    if len(on) == 0:
        return []
    ep = Q.episode_mask(fps, on, en, bs)
    n, st = len(fps), Q.PRIMARY.startup
    near = np.zeros(n, bool)
    for s in np.flatnonzero(ep):
        near[max(0, s - GAP):min(n, s + GAP + 1)] = True
    ctrl = np.zeros(n, bool)
    ctrl[st:] = True
    ctrl &= ~near & ~np.isnan(fps)
    if ctrl.sum() < MIN_CTRL:
        return []
    series = {f: c.X[f].to_numpy(float) for f in FEATURES}
    series["fps"] = fps
    out_of = {}
    for f, x in series.items():
        lo, hi = np.percentile(x[ctrl], [5, 95])
        with np.errstate(invalid="ignore"):
            out_of[f] = (x < lo) | (x > hi)
    rows = []
    for t in on:
        r = dict(call_id=c.call_id, t=int(t))
        for f, x in series.items():
            k = 0
            while k < MAXK:
                u = t - 1 - k
                if u < st or ep[u] or (f == "fps" and np.isnan(x[u])) or not out_of[f][u]:
                    break
                k += 1
            r[f"k_{f}"] = k
            ex = t
            for u in range(t - MAXK, t):
                if u >= st and not ep[u] and not (f == "fps" and np.isnan(x[u])) and out_of[f][u]:
                    ex = u
                    break
            r[f"exit_{f}"] = ex
        rows.append(r)
    return rows


def main():
    t0 = time.time()
    res, orows = [], []
    pvals = {}
    for app in APPS:
        base, cids = F.load_base(app)
        man = Q.read_manifest("../manifest.csv")
        man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, _ = Q.load_all(man, F.CACHE, variant="down", setting="ipudp")
        calls = {c.call_id: c for c in calls if c.call_id in base}
        ids = sorted(cids)
        O = pd.DataFrame([r for c in ids for r in call_onsets(calls[c], base[c])])
        O["app"] = app
        for f in FEATURES:
            O[f"lead_{f}"] = O[f"k_{f}"] - O["k_fps"]
            O[f"lead_first_{f}"] = O["exit_fps"] - O[f"exit_{f}"]
        O["lead_either"] = O[["k_bytes", "k_iat_std"]].max(axis=1) - O["k_fps"]
        orows.append(O)
        W = F.weights(len(ids))
        idx = {c: i for i, c in enumerate(ids)}
        M = np.zeros((len(ids), len(O)))                       # call x onset incidence: W @ M = onset weights
        for j, c in enumerate(O.call_id):
            M[idx[c], j] = 1.0
        Wo = W @ M                                              # B x onsets
        for col, primary in [("lead_bytes", True), ("lead_iat_std", True), ("lead_either", False),
                             ("lead_first_bytes", False), ("lead_first_iat_std", False)]:
            x = O[col].to_numpy(float)
            pos, neg = (x > 0).astype(float), (x < 0).astype(float)
            with np.errstate(all="ignore"):
                bm = (Wo @ x) / Wo.sum(1)
                bp, bn = (Wo @ pos) / Wo.sum(1), (Wo @ neg) / Wo.sum(1)
                bmed = np.array([wmedian(x, w) for w in Wo])
            r = dict(app=app, statistic=col, primary=primary, onsets=len(x), calls=O.call_id.nunique(),
                     mean_lead=x.mean(), median_lead=float(np.median(x)), share_traffic_first=pos.mean(),
                     share_fps_first=neg.mean(), share_tie=float((x == 0).mean()), diff=pos.mean() - neg.mean())
            for nm, arr in (("mean_lead", bm), ("median_lead", bmed), ("share_traffic_first", bp),
                            ("share_fps_first", bn), ("diff", bp - bn)):
                r[f"{nm}_lo"], r[f"{nm}_hi"] = F.ci(arr)
            d = bp - bn
            r["p_boot"] = float(min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0))))
            r["decision"] = "supported" if r["diff_lo"] > 0 else "contradicted" if r["diff_hi"] < 0 else "not established"
            if primary:
                pvals[(app, col)] = r["p_boot"]
            res.append(r)
    T = pd.DataFrame(res)
    order = sorted(pvals, key=pvals.get)
    holm, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(order) - i) * pvals[k]))
        holm[k] = run
    T["p_holm"] = [holm.get((a, s), np.nan) for a, s in zip(T.app, T.statistic)]
    T.to_csv(F.OUT / "t5_precedence.csv", index=False)
    pd.concat(orows).to_csv(F.OUT / "t5_precedence_onsets.csv", index=False)
    F.write_meta(F.OUT / "t5_precedence_meta.json", "T5", t0, dict(range="[p5, p95] of control rows", gap=GAP,
                                                                  min_control=MIN_CTRL, max_run=MAXK))
    pd.set_option("display.width", 250)
    print(T.round(3).to_string(index=False))


def wmedian(x, w):
    m = w > 0
    if not m.any():
        return np.nan
    xs, ws = x[m], w[m]
    o = np.argsort(xs, kind="stable")
    cw = np.cumsum(ws[o])
    return float(xs[o][np.searchsorted(cw, 0.5 * cw[-1])])


if __name__ == "__main__":
    main()
