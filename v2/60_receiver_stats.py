"""S1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 3): how much warning does a privileged receiver-side observer get?

Random forest (fixed settings) on WebRTC receiver statistics (receiver_stats.py) with a 1 s reporting delay:
  A  receiver statistics alone (no frame-counter series)                       [primary]
  B  receiver statistics + the 32 IP/UDP features
  C  receiver statistics + the telemetry baseline's frame-rate-history inputs   [secondary]
Same calls, folds (seed 2000 + draw, asserted equal to the score store), targets, h = 1 and fa10 validation rule as
the main grid. References on the same test calls: the IP/UDP model (score store) and the telemetry baseline
(frame-rate history only; main-grid per-call results).

Usage (from v2/): python 60_receiver_stats.py --draw 0 ; python 60_receiver_stats.py --combine
Outputs: results/final/s1/draw<r>.pkl ; --combine: results/final/s1_receiver_stats.csv (+ _meta.json)
"""
import argparse
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q
import receiver_stats as RS

s42, cv = F.s42, F.cv
OUT = F.OUT / "s1"
APPS = ("meet", "teams")
MODELS = ("A: receiver statistics", "B: statistics + IP/UDP", "C: statistics + frame-rate history")


def series_cache(app, cids):
    """Receiver series per call (computed once from the raw label files; stored next to the feature cache)."""
    path = Path(f"{F.CACHE}_rxstats_{app}.pkl")
    if path.exists():
        R = pickle.loads(path.read_bytes())
        if set(cids) <= set(R):
            return R
    man = Q.read_manifest("../manifest.csv").set_index("call_id")
    R = {c: RS.receiver_series(man.at[c, "label_path"]) for c in cids}
    path.write_bytes(pickle.dumps(R))
    return R


def inputs(app):
    base, cids = F.load_base(app)
    R = series_cache(app, cids)
    for c in cids:
        assert len(R[c]) == base[c]["n"], f"{c}: receiver grid {len(R[c])} != label grid {base[c]['n']}"
        A = RS.delayed_features(R[c]).to_numpy(float)
        base[c]["XM"] = {MODELS[0]: A, MODELS[1]: np.hstack([base[c]["X"], A]),
                         MODELS[2]: np.hstack([A, Q.telemetry_features(base[c]["fps"])])}
    return base, cids


def run(a):
    t0 = time.time()
    out = {}
    for app in APPS:
        base, cids = inputs(app)
        store = F.load_store(app, draw=a.draw)
        ge = {}
        for c in cids:
            ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
        folds = cv.make_folds(ge, np.random.default_rng(2000 + a.draw), cv.K)
        k_of = {g: i for i, f in enumerate(folds) for g in f}
        fold_of = {c: k_of[base[c]["key"]] for c in cids}
        assert fold_of == store["fold_of"], f"{app}: folds differ from the score store"
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        parts = {m: {} for m in MODELS}
        for k in range(cv.K):
            te = [c for c in cids if fold_of[c] == k]
            va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
            tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
            for m in MODELS:
                fit = s42.rf().fit(np.concatenate([base[c]["XM"][m][base[c]["v"]] for c in tr]), ytr)
                sc = dict(zip(vt, np.split(fit.predict_proba(np.concatenate([base[c]["XM"][m] for c in vt]))[:, 1],
                                           cuts)))
                thr = s42.thresholds(sc, base, va, 1)[0]["fa10"]
                for c in te:
                    parts[m][c] = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], 1)
            print(f"  {app} draw {a.draw} fold {k + 1}/{cv.K} ({time.time() - t0:.0f} s)", flush=True)
        out[app] = dict(parts=parts, n_features={m: base[cids[0]]["XM"][m].shape[1] for m in MODELS})
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "S1", t0, dict(draw=a.draw, statistics=RS.STATS,
                                                                  context=list(RS.CONTEXT), reporting_delay_s=1))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    t0 = time.time()
    D = [pickle.load(open(OUT / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    rows = []
    for app in APPS:
        base, ids = F.load_base(app)
        ids = sorted(ids)
        W = F.weights(len(ids))
        ref_ip = [F.parts_for(F.load_store(app, draw=r), base, "random_forest", 1, "fa10") for r in F.DRAWS]
        ref_tel = []
        for r in F.DRAWS:
            mg = pickle.load(open(Path("results/main") / f"cv_in_lab_{app}_shift1_rtpcalls_draw{r}_parts.pkl", "rb"))
            pos = {c: i for i, c in enumerate(mg["order"])}
            ref_tel.append({c: mg["parts"]["fa10"][("telemetry_rf", 1)][pos[c]] for c in ids})
        R = {"IP/UDP model": F.five_draw(ref_ip, ids, W),
             "telemetry baseline (frame-rate history)": F.five_draw(ref_tel, ids, W)}
        for m in MODELS:
            R[m] = F.five_draw([d[app]["parts"][m] for d in D], ids, W)
        pairs = {MODELS[0]: "IP/UDP model", MODELS[1]: "IP/UDP model",
                 MODELS[2]: "telemetry baseline (frame-rate history)"}
        for name, x in R.items():
            nf = D[0][app]["n_features"].get(name, base[ids[0]]["X"].shape[1] if name == "IP/UDP model"
                                             else Q.telemetry_features(np.zeros(20)).shape[1])
            row = dict(app=app, model=name, features=nf)
            for k in ("share_ge3", "recall", "fa_per_hour", "precision"):
                lo, hi = F.ci(x[k][2])
                row.update({k: x[k][0], f"{k}_lo": lo, f"{k}_hi": hi})
            refs = [pairs[name]] if name in pairs else []
            if name == MODELS[1]:
                refs.append(MODELS[0])
            for ref in refs:
                tag = {"IP/UDP model": "ipudp", MODELS[0]: "A",
                       "telemetry baseline (frame-rate history)": "telemetry"}[ref]
                for k in ("share_ge3", "recall"):
                    lo, hi = F.ci(x[k][2] - R[ref][k][2])
                    row.update({f"{k}_minus_{tag}": x[k][0] - R[ref][k][0], f"{k}_minus_{tag}_lo": lo,
                                f"{k}_minus_{tag}_hi": hi})
            rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "s1_receiver_stats.csv", index=False)
    F.write_meta(F.OUT / "s1_receiver_stats_meta.json", "S1 combine", t0)
    pd.set_option("display.width", 250)
    show = ["app", "model", "features", "share_ge3", "share_ge3_lo", "share_ge3_hi", "recall", "fa_per_hour"] + \
        [c for c in T.columns if "_minus_" in c and c.startswith("share_ge3") and not c.endswith(("_lo", "_hi"))]
    print((T[show].assign(**{c: T[c] * 100 for c in show if c.startswith(("share", "recall"))})).round(1)
          .to_string(index=False))
    for c in [c for c in T.columns if c.startswith("share_ge3_minus_") and not c.endswith(("_lo", "_hi"))]:
        for _, r in T[T[c].notna()].iterrows():
            print(f"  {r.app} {r.model} {c}: {100 * r[c]:+.1f} [{100 * r[c + '_lo']:+.1f}, {100 * r[c + '_hi']:+.1f}]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
