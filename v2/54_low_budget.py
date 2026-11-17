"""R1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: operating curve with the threshold grid extended at low budgets.

Per fold, method, horizon and budget b: the protocol threshold (stored by 42_score_store.py) if the protocol grid met b
on the validation calls; otherwise the search continues over every distinct validation score above the 99th
percentile up to the maximum (largest validation recall with FA/h <= b, ties to the lower FA/h); if none meets b the
fold is "budget not reachable" and the method issues no alarm on that test fold. Cells reachable with the protocol
grid reproduce T2 exactly (asserted at 10 and 20 FA/h). Secondary: shares over reachable folds only.

Usage (from v2/): python 54_low_budget.py
Outputs: results/final/r1_operating_curve.csv, r1_operating_curve_diffs.csv, r1_validation_hours.csv, _meta.json
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

cv = F.cv
APPS, HS, BUDGETS = ("meet", "teams"), (1, 3, 5), (1, 2, 5, 10, 20)
METHODS = {("ipudp", "random_forest"): "Network model, IP/UDP", ("rtp", "random_forest"): "Network model, IP/UDP + RTP",
           ("ipudp", "traffic_change"): "Traffic-change rule", ("ipudp", "random"): "Random alarms"}


def extended_threshold(sc, base, va, h, b):
    vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
    allv = np.concatenate([s[v] for s, v in zip(vs, vv)])
    ext = np.unique(allv[allv > np.quantile(allv, 0.99)])
    rows = [r for r in cv.val_table(vs, vv, vo, h, ext) if not np.isnan(r[1]) and r[1] <= b]
    if not rows:
        return None
    return max(rows, key=lambda r: (r[2], -r[1]))[0]


def thresholds(store, base, meth, h):
    """fold -> {budget: threshold or None (not reachable)}, plus how each was set."""
    out, how = {}, {}
    for k, fk in store["folds"].items():
        out[k], how[k] = {}, {}
        for b in BUDGETS:
            if fk["budget_met"][(meth, h)][f"fa{b}"]:
                out[k][b], how[k][b] = fk["thr"][(meth, h)][f"fa{b}"], "protocol"
            else:
                t = extended_threshold(fk["scores"][(meth, h)], base, fk["va"], h, b)
                out[k][b], how[k][b] = t, ("extended" if t is not None else "not reachable")
    return out, how


def parts(store, base, meth, h, thr, b):
    P = {}
    for k, fk in store["folds"].items():
        t = thr[k][b]
        for c in fk["te"]:
            fired = Q.alarm_list(fk["scores"][(meth, h)][c], t) if t is not None else np.array([], int)
            P[c] = Q.score_call(fired, base[c]["on"], base[c]["v"], h)
    return P


def main():
    t0 = time.time()
    t2 = pd.read_csv(F.OUT / "t2_operating_curve.csv")
    rows, drows, vh = [], [], []
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        stores = {s: [F.load_store(app, s, r) for r in F.DRAWS] for s in ("ipudp", "rtp")}
        for r, st in enumerate(stores["ipudp"]):
            for k, fk in st["folds"].items():
                vh.append(dict(app=app, draw=r, fold=k, val_calls=len(fk["va"]),
                               val_hours=sum(base[c]["v"].sum() for c in fk["va"]) / 3600))
        for h in HS:
            res = {}
            for (s, m), name in METHODS.items():
                ths = [thresholds(st, base, m, h) for st in stores[s]]
                for b in BUDGETS:
                    P = [parts(st, base, m, h, th[0], b) for st, th in zip(stores[s], ths)]
                    res[(s, m, b)] = F.five_draw(P, ids, W)
                    how = [th[1][k][b] for th in ths for k in th[1]]
                    row = dict(app=app, h=h, setting=s, method=m, label=name, budget=b,
                               folds_protocol=how.count("protocol"), folds_extended=how.count("extended"),
                               folds_not_reachable=how.count("not reachable"))
                    for key in ("share_ge3", "fa_per_hour", "recall"):
                        pt, per, arr = res[(s, m, b)][key]
                        lo, hi = F.ci(arr)
                        row.update({key: pt, f"{key}_lo": lo, f"{key}_hi": hi})
                    # secondary: only test folds whose budget was reachable
                    ok_parts = []
                    for st, th in zip(stores[s], ths):
                        keep = {c for k, fk in st["folds"].items() if th[0][k][b] is not None for c in fk["te"]}
                        Pd = parts(st, base, m, h, th[0], b)
                        ok_parts.append([Pd[c] for c in keep])
                    ev = sum(sum(p["events"] for p in pl) for pl in ok_parts)
                    row["share_ge3_reachable_only"] = (sum(sum(p["warned_dw3"] for p in pl) for pl in ok_parts) / ev
                                                       if ev else np.nan)
                    row["onsets_reachable_only_mean"] = ev / len(ok_parts)
                    rows.append(row)
                    if b in (10, 20):
                        q = t2[(t2.app == app) & (t2.h == h) & (t2.setting == s) & (t2.method == m) & (t2.budget == b)]
                        assert row["folds_protocol"] == 25 and abs(q.share_ge3.iloc[0] - row["share_ge3"]) < 1e-12, \
                            (app, h, s, m, b)
            for b in BUDGETS:
                for s in ("ipudp", "rtp"):
                    for ref in ("random", "traffic_change"):
                        a, c = res[(s, "random_forest", b)], res[("ipudp", ref, b)]
                        lo, hi = F.ci(a["share_ge3"][2] - c["share_ge3"][2])
                        drows.append(dict(app=app, h=h, budget=b, comparison=f"model ({s}) - {ref}",
                                          share_ge3=a["share_ge3"][0] - c["share_ge3"][0], lo=lo, hi=hi))
                a, c = res[("rtp", "random_forest", b)], res[("ipudp", "random_forest", b)]
                lo, hi = F.ci(a["share_ge3"][2] - c["share_ge3"][2])
                drows.append(dict(app=app, h=h, budget=b, comparison="RTP - IP/UDP (model)",
                                  share_ge3=a["share_ge3"][0] - c["share_ge3"][0], lo=lo, hi=hi))
    T, D, V = pd.DataFrame(rows), pd.DataFrame(drows), pd.DataFrame(vh)
    T.to_csv(F.OUT / "r1_operating_curve.csv", index=False)
    D.to_csv(F.OUT / "r1_operating_curve_diffs.csv", index=False)
    V.to_csv(F.OUT / "r1_validation_hours.csv", index=False)
    F.write_meta(F.OUT / "r1_operating_curve_meta.json", "R1", t0, dict(budgets=BUDGETS, horizons=HS))
    pd.set_option("display.width", 250)
    print(V.groupby("app").val_hours.describe().round(3).to_string())
    k = T[T.h == 1][["app", "label", "budget", "share_ge3", "share_ge3_lo", "share_ge3_hi", "fa_per_hour",
                     "folds_protocol", "folds_extended", "folds_not_reachable", "share_ge3_reachable_only"]].copy()
    for c in ("share_ge3", "share_ge3_lo", "share_ge3_hi", "share_ge3_reachable_only"):
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))
    dd = D[(D.h == 1) & (D.budget <= 5)].copy()
    for c in ("share_ge3", "lo", "hi"):
        dd[c] = (100 * dd[c]).round(1)
    print(dd.to_string(index=False))


if __name__ == "__main__":
    main()
