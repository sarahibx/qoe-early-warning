"""T4 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: warning relative to the decline start of the frame rate.

Decline start d of an onset t (baseline b in force at t): walk back from t - 1 while fps < 0.9 b; d = earliest second
of that run (d = t if fps(t - 1) >= 0.9 b). The walk stops at a second without a label, at the startup, or inside an
earlier episode (flagged censored). D = t - d.
Re-scoring: the main grid's credited alarms (fa10, h = 1, credit rule relative to the onset, unchanged); for a credited
alarm on row s, warning before the decline start = d - s - 1 - 0.083 s. Shares over all onsets, five-draw mean,
profile-level bootstrap (B = 2000).

Usage (from v2/): python 46_decline_start.py
Outputs: results/final/t4_decline_start.csv (shares), t4_decline_onsets.csv (per onset D), _meta.json
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
FRAC = 0.9
METHODS = {("ipudp", "random_forest"): "network model, IP/UDP", ("rtp", "random_forest"): "network model, IP/UDP + RTP",
           ("ipudp", "traffic_change"): "traffic-change rule", ("ipudp", "random"): "random alarms"}
THRESH = {"onset_ge3": None, "decline_ge0": 0, "decline_ge1": 1, "decline_ge3": 3}


def decline_starts(d):
    fps, on, en, bs = d["fps"], d["on"], d["en"], d["bases"]
    ep = Q.episode_mask(fps, on, en, bs)
    st = Q.PRIMARY.startup
    out = []
    for i, t in enumerate(on):
        b = bs[t]
        s, cens = t, False
        while True:
            u = s - 1
            if u < st or np.isnan(fps[u]) or ep[u]:            # u < t, so ep[u] is an earlier episode
                cens = True
                break
            if fps[u] < FRAC * b:
                s = u
            else:
                break
        out.append((int(t), int(s), bool(cens)))
    return out


def main():
    t0 = time.time()
    rows, orows = [], []
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        dec = {c: {t: (s, cz) for t, s, cz in decline_starts(base[c])} for c in ids}
        for c in ids:
            for t, (s, cz) in dec[c].items():
                orows.append(dict(app=app, call_id=c, t=t, decline_start=s, D=t - s, censored=cz,
                                  baseline=base[c]["bases"][t]))
        stores = {s: [F.load_store(app, s, r) for r in F.DRAWS] for s in ("ipudp", "rtp")}
        for (s, m), name in METHODS.items():
            # per draw: per-call counts of onsets meeting each threshold
            acc = {k: [] for k in THRESH}
            ev = None
            for st in stores[s]:
                P = F.parts_for(st, base, m, 1, "fa10")
                cnt = {k: np.zeros(len(ids)) for k in THRESH}
                ev = np.zeros(len(ids))
                for i, c in enumerate(ids):
                    p = P[c]
                    ev[i] = p["events"]
                    for t, lead in zip(p["onsets"], p["onset_leads"]):
                        if lead is None:
                            continue
                        alarm_row = t - lead
                        w_on = t - alarm_row - 1 - Q.PROCESSING_S
                        w_dec = dec[c][t][0] - alarm_row - 1 - Q.PROCESSING_S
                        cnt["onset_ge3"][i] += w_on >= 3
                        for k, x in THRESH.items():
                            if x is not None:
                                cnt[k][i] += w_dec >= x
                for k in THRESH:
                    acc[k].append(cnt[k])
            r = dict(app=app, setting=s, method=m, label=name, onsets=int(ev.sum()))
            for k in THRESH:
                pts = [x.sum() / ev.sum() for x in acc[k]]
                bs = np.mean([(W @ x) / (W @ ev) for x in acc[k]], axis=0)
                lo, hi = F.ci(bs)
                r.update({k: float(np.mean(pts)), f"{k}_lo": lo, f"{k}_hi": hi})
            if m == "random_forest" and s == "ipudp":      # check: onset_ge3 equals the main-grid endpoint
                q = pd.read_csv("results/main/settings_summary.csv")
                q = q[(q.app == app) & (q.setting == s) & (q.method == m) & (q.rule == "fa10") & (q.h == 1)].iloc[0]
                assert abs(q.share_ge3 - r["onset_ge3"]) < 1e-12
            rows.append(r)
    T, O = pd.DataFrame(rows), pd.DataFrame(orows)
    T.to_csv(F.OUT / "t4_decline_start.csv", index=False)
    O.to_csv(F.OUT / "t4_decline_onsets.csv", index=False)
    summ = O.groupby("app").agg(onsets=("D", "size"), D_median=("D", "median"), D_mean=("D", "mean"),
                                D_ge1=("D", lambda x: (x >= 1).mean()), D_ge3=("D", lambda x: (x >= 3).mean()),
                                censored=("censored", "sum"))
    summ.to_csv(F.OUT / "t4_decline_summary.csv")
    F.write_meta(F.OUT / "t4_decline_start_meta.json", "T4", t0, dict(fraction=FRAC))
    pd.set_option("display.width", 250)
    k = T.copy()
    for c in [c for c in T.columns if c.startswith(("onset", "decline"))]:
        k[c] = (100 * k[c]).round(1)
    print(k.to_string(index=False))
    print(summ.round(3).to_string())
    print(O.groupby(["app", "D"]).size().unstack(0).fillna(0).astype(int).to_string())


if __name__ == "__main__":
    main()
