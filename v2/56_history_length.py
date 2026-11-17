"""R4 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: feature history length 5, 11 (main grid) and 20 s.

The four relative-level features (pkts, bytes, bursts, iat_mean over the median of the previous window) use the
previous H - 1 s (min 3); for H = 20 the 20 s rolling mean and std of the same four series are added. Every other
column is unchanged. Random forest, IP/UDP, h = 1, fa10, Meet and Teams, the main grid's folds (from the score store)
and five draws. H = 11 rebuilds the main-grid features exactly (asserted) and reproduces its results.

Usage (from v2/): python 56_history_length.py   -> results/final/r4_history_length.csv (+ _meta.json)
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

s42 = F.s42
APPS, HISTS = ("meet", "teams"), (5, 11, 20)
SERIES = ("pkts", "bytes", "bursts", "iat_mean")


def rebuild(X, cols, H):
    """X: the 32 main-grid columns of one call (DataFrame). Returns the matrix for history H."""
    out = X.copy()
    for c in SERIES:
        s = X[c]
        med = s.shift(1).rolling(H - 1, min_periods=3).median()
        out[f"{c}_rel10"] = (s / (med + 1e-9)).where(med.notna(), 1.0)
        if H == 20:
            out[f"{c}_m20"] = s.rolling(20, min_periods=1).mean()
            out[f"{c}_std20"] = s.rolling(20, min_periods=2).std()
    out = out.replace([np.inf, -np.inf], 0.0).fillna(0.0)
    return out[cols + [c for c in out.columns if c not in cols]].to_numpy(float)


def main():
    t0 = time.time()
    rows = []
    for app in APPS:
        base, _, cids, cols = s42.load_app(app, "ipudp", F.CACHE)
        man = Q.read_manifest("../manifest.csv")
        man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, _ = Q.load_all(man, F.CACHE, with_rtp=False, variant="down")
        Xdf = {c.call_id: c.X[cols] for c in calls if c.call_id in base}
        ids = sorted(cids)
        W = F.weights(len(ids))
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        res = {}
        for H in HISTS:
            XH = {c: rebuild(Xdf[c], cols, H) for c in cids}
            if H == 11:
                assert all(np.allclose(XH[c], base[c]["X"], equal_nan=True) for c in cids), "H = 11 rebuild differs"
            P_draws, nfeat = [], XH[cids[0]].shape[1]
            for r in F.DRAWS:
                st = F.load_store(app, "ipudp", r)
                P = {}
                for k, fk in st["folds"].items():
                    te, va, tr = fk["te"], fk["va"], fk["tr"]
                    vt = va + te
                    cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                    m = s42.rf().fit(np.concatenate([XH[c][base[c]["v"]] for c in tr]),
                                     np.concatenate([Y[c][base[c]["v"]] for c in tr]))
                    sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([XH[c] for c in vt]))[:, 1], cuts)))
                    thr, _ = s42.thresholds(sc, base, va, 1)
                    for c in te:
                        P[c] = Q.score_call(Q.alarm_list(sc[c], thr["fa10"]), base[c]["on"], base[c]["v"], 1)
                P_draws.append(P)
                print(f"  {app} H={H} draw {r} done ({time.time() - t0:.0f} s)", flush=True)
            res[H] = F.five_draw(P_draws, ids, W)
            if H == 11:
                ref = F.five_draw([F.parts_for(F.load_store(app, "ipudp", r), base, "random_forest", 1, "fa10")
                                   for r in F.DRAWS], ids, W)
                assert abs(ref["share_ge3"][0] - res[11]["share_ge3"][0]) < 1e-12, "H = 11 does not reproduce"
            row = dict(app=app, history_s=H, features=nfeat)
            for k in ("share_ge3", "recall", "fa_per_hour"):
                lo, hi = F.ci(res[H][k][2])
                row.update({k: res[H][k][0], f"{k}_lo": lo, f"{k}_hi": hi})
            rows.append(row)
        for row in rows:
            if row["app"] == app and row["history_s"] != 11:
                for k in ("share_ge3", "recall"):
                    d = res[row["history_s"]][k][2] - res[11][k][2]
                    lo, hi = F.ci(d)
                    row.update({f"{k}_minus_11": res[row["history_s"]][k][0] - res[11][k][0],
                                f"{k}_minus_11_lo": lo, f"{k}_minus_11_hi": hi})
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "r4_history_length.csv", index=False)
    F.write_meta(F.OUT / "r4_history_length_meta.json", "R4", t0, dict(histories=HISTS))
    pd.set_option("display.width", 250)
    k = T.copy()
    for c in [c for c in T.columns if c.startswith(("share", "recall"))]:
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
