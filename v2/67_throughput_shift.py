"""U4 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): shift within an application.

Throughput tertiles: calls split by the tertiles of their profile's mean throughput f1 within the application (low:
f1 <= 1/3 quantile, mid: <= 2/3 quantile, high: above). For each held-out tertile: test = its calls; the profiles of the
other two tertiles get five folds by the main-grid fold rule (seed 2000 + draw); fold 0 = validation (fa10
threshold), folds 1-4 = training. Random forest, IP/UDP, h = 1. Reference: the standard in-application result on the
same test calls (score store), paired.
Pooled Meet + Teams model: stored per-call results of the transfer experiment (34_transfer.py: union-profile folds,
trained and validated on both applications), paired against its in-application condition on the same folds.

Usage (from v2/): python 67_throughput_shift.py --draw 0 ; python 67_throughput_shift.py --combine
Outputs: results/final/u4/draw<r>.pkl ; --combine: results/final/u4_shift.csv (+ meta)
"""
import argparse
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

s42, cv = F.s42, F.cv
OUT = F.OUT / "u4"
APPS = ("meet", "teams")
TERT = ("low", "mid", "high")


def tertiles(ids):
    f1 = np.array([F.fields(c)[0] for c in ids], float)
    q1, q2 = np.quantile(f1, [1 / 3, 2 / 3])
    return {c: TERT[0] if f <= q1 else TERT[1] if f <= q2 else TERT[2] for c, f in zip(ids, f1)}, (q1, q2)


def run(a):
    t0 = time.time()
    out = {}
    for app in APPS:
        base, cids = F.load_base(app)
        tert, _ = tertiles(cids)
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        parts = {}
        for j in TERT:
            te = [c for c in cids if tert[c] == j]
            pool = [c for c in cids if tert[c] != j]
            ge = {}
            for c in pool:
                ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
            folds = cv.make_folds(ge, np.random.default_rng(2000 + a.draw), cv.K)
            k_of = {g: i for i, f in enumerate(folds) for g in f}
            va = [c for c in pool if k_of[base[c]["key"]] == 0]
            tr = [c for c in pool if k_of[base[c]["key"]] != 0]
            assert not ({base[c]["key"] for c in te} & {base[c]["key"] for c in tr + va}), "profile leak"
            m = s42.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                             np.concatenate([Y[c][base[c]["v"]] for c in tr]))
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))
            thr = s42.thresholds(sc, base, va, 1)[0]["fa10"]
            for c in te:
                parts[c] = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], 1)
            print(f"  {app} draw {a.draw} held-out {j}: {len(te)} test calls, {len(tr)} training, {len(va)} validation "
                  f"({time.time() - t0:.0f} s)", flush=True)
        out[app] = parts
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "U4", t0, dict(draw=a.draw))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def summarise(name_a, xa, name_b, xb, extra):
    row = dict(extra, condition=name_a, reference=name_b)
    for k in ("share_ge3", "recall", "fa_per_hour"):
        lo, hi = F.ci(xa[k][2])
        row.update({k: xa[k][0], f"{k}_lo": lo, f"{k}_hi": hi, f"{k}_reference": xb[k][0]})
    for k in ("share_ge3", "fa_per_hour"):
        lo, hi = F.ci(xa[k][2] - xb[k][2])
        row.update({f"{k}_minus_reference": xa[k][0] - xb[k][0], f"{k}_minus_reference_lo": lo,
                    f"{k}_minus_reference_hi": hi})
    return row


def combine(a):
    t0 = time.time()
    D = [pickle.load(open(OUT / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    TR = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in F.DRAWS]
    rows = []
    for app in APPS:
        base, cids = F.load_base(app)
        tert, (q1, q2) = tertiles(cids)
        std = [F.parts_for(F.load_store(app, draw=r), base, "random_forest", 1, "fa10") for r in F.DRAWS]
        for j in TERT:
            ids = sorted(c for c in cids if tert[c] == j)
            W = F.weights(len(ids))
            xa = F.five_draw([d[app] for d in D], ids, W)
            xb = F.five_draw(std, ids, W)
            rows.append(summarise(f"held-out tertile ({j})", xa, "in-app, same calls", xb, dict(
                app=app, calls=len(ids), onsets=int(sum(len(base[c]["on"]) for c in ids)),
                f1_range_kbps=f"<= {q1:.0f}" if j == "low" else f"{q1:.0f}-{q2:.0f}" if j == "mid" else f"> {q2:.0f}")))
        ids = TR[0][(app, "order")]
        W = F.weights(len(ids))
        xa = F.five_draw([t[(app, "parts")][("pooled", "fa10")] for t in TR], ids, W)
        xb = F.five_draw([t[(app, "parts")][("in-app", "fa10")] for t in TR], ids, W)
        rows.append(summarise("pooled Meet + Teams model", xa, "in-app, union-profile folds", xb, dict(
            app=app, calls=len(ids), onsets=int(sum(len(base[c]["on"]) for c in ids if c in base)), f1_range_kbps="")))
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "u4_shift.csv", index=False)
    F.write_meta(F.OUT / "u4_shift_meta.json", "U4 combine", t0)
    for _, r in T.iterrows():
        print(f"{r.app:6s} {r.condition:28s} {r.f1_range_kbps:>10s} calls {r.calls:3d} onsets {r.onsets:3d}  share "
              f"{100 * r.share_ge3:5.1f} [{100 * r.share_ge3_lo:4.1f}, {100 * r.share_ge3_hi:4.1f}] FA/h "
              f"{r.fa_per_hour:5.1f} | ref {100 * r.share_ge3_reference:5.1f} FA/h {r.fa_per_hour_reference:5.1f} | "
              f"diff {100 * r.share_ge3_minus_reference:+.1f} [{100 * r.share_ge3_minus_reference_lo:+.1f}, "
              f"{100 * r.share_ge3_minus_reference_hi:+.1f}]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
