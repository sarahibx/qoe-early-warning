"""Matched-false-alarm comparisons (docs/NEXT_STEPS_PLAN.md, Tier 1 item 1; added after the protocol, reported as a
supplementary analysis beside the primary validation-budget results).

Validation-chosen thresholds can reach different FA/h on test for different methods (most visibly for transfer and
pooling), which mixes ranking quality with calibration. Here every method is compared on its whole test curve:
share of onsets warned >= 3 s against FA/h, with the threshold swept on the pooled out-of-fold TEST scores ("oracle"
operating points: not deployable, but they compare rankings at an equal false-alarm rate).
  * share_at<b>: the largest share reached with FA/h <= b, b in {5, 10, 20};
  * pauc20: mean of share_at(b) over b = 0.5, 1.0, ..., 20 (normalised partial area under the curve).
Paired call-level bootstrap (calls sorted by id, B = 1000, seed 12345, the main-grid resamples); five-draw mean,
range and CI of the mean (per-draw bootstrap arrays averaged), as 29_combine_settings.py.

Stage 1 (--scores): recomputes the out-of-fold test scores of the main grid for one app and draw (same RTP-eligible
calls, folds and models as 05_cv_eval.py): random_forest on IP/UDP and on RTP features, telemetry_rf,
telemetry_rf_d0 and traffic_change. Check: the IP/UDP and RTP random forests reproduce the main-grid fa10 counts.
Transfer scores come from 34_transfer.py (saved in results/transfer/transfer_draw<r>.pkl).
Stage 2 (--curves): curves and comparisons -> results/matched/matched_fa.csv, matched_fa_pairwise.csv.

Usage (from v2/):
  python 36_matched_fa.py --scores --manifest ../manifest.csv --cache <dir> --app meet --draw 0
  python 36_matched_fa.py --curves [--draws 5]
"""
import argparse
import json
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

warnings.filterwarnings("ignore")
cv = H.cv
OUT = Path("results/matched")
BUDGETS = (5, 10, 20)
GRID = np.arange(0.5, 20.01, 0.5)
N_THR = 150
METRICS = [f"share_at{b}" for b in BUDGETS] + ["pauc20"]


def rf():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=0)


# ------------------------------------------------------------------ stage 1: main-grid scores
def build(manifest, cache, app):
    Q.set_protocol(label="received", window="corrected", setting="rtp")
    man = Q.read_manifest(manifest)
    man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, _ = Q.load_all(man, cache, variant="down", setting="rtp")
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    calls = [c for c in calls if c.call_id in ok]
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = list(calls[0].X.columns)
    ip = [j for j, c in enumerate(cols) if not c.startswith("rtp_")]
    base, ge = {}, {}
    for c in calls:
        assert list(c.X.columns) == cols
        fps = Q.shift_labels(c.fps, 1)
        on, en, _, bs = Q.detect_events_ext(fps)
        X = c.X[cols].to_numpy(float)
        base[c.call_id] = dict(rtp=X, ipudp=X[:, ip], T=Q.telemetry_features(fps), T0=Q.telemetry_features(fps, 0),
                               br=c.X["bytes_rel10"].to_numpy(float), v=Q.valid_mask_recover(fps, on, en, bs), on=on,
                               n=len(c.fps), key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    return [c.call_id for c in calls], base, ge


def scores(a):
    cids, base, ge = build(a.manifest, a.cache, a.app)
    h = 1
    Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids}
    folds = cv.make_folds(ge, np.random.default_rng(2000 + a.draw), cv.K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    learned = {"random_forest|ipudp": "ipudp", "random_forest|rtp": "rtp", "telemetry_rf": "T", "telemetry_rf_d0": "T0"}
    S = {m: {} for m in list(learned) + ["traffic_change"]}
    parts = {m: [] for m in ("random_forest|ipudp", "random_forest|rtp")}
    for k in range(cv.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
        vt = va + te
        cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
        ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
        for m, key in learned.items():
            mdl = rf().fit(np.concatenate([base[c][key][base[c]["v"]] for c in tr]), ytr)
            sc = dict(zip(vt, np.split(mdl.predict_proba(np.concatenate([base[c][key] for c in vt]))[:, 1], cuts)))
            for c in te:
                S[m][c] = sc[c].astype(np.float32)
            if m in parts:
                thr = H.fold_thresholds(sc, base, va, h, rules=("fa10",))["fa10"]
                parts[m] += [Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], h) for c in te]
        for c in te:
            S["traffic_change"][c] = np.clip(1.0 - base[c]["br"], 0, 1).astype(np.float32)
        print(f"fold {k + 1}/{cv.K} done", flush=True)
    check = {}
    for m, tag in (("random_forest|ipudp", "rtpcalls"), ("random_forest|rtp", "rtp")):
        ref = pickle.load(open(Path("results/main") / f"cv_in_lab_{a.app}_shift1_{tag}_draw{a.draw}_parts.pkl", "rb"))
        x, y = Q.aggregate(parts[m]), Q.aggregate(ref["parts"]["fa10"][("random_forest", 1)])
        check[m] = all(int(x[k]) == int(y[k]) for k in ("events", "warned", "false_alarms"))
    print("reproduces main grid (fa10):", check, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"scores_{a.app}_draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(dict(scores=S, app=a.app, draw=a.draw, check=check), fh)


# ------------------------------------------------------------------ stage 2: curves
def labels(manifest, cache, app):
    Q.set_protocol(label="received", window="corrected", setting="ipudp")
    man = Q.read_manifest(manifest)
    man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, _ = Q.load_all(man, cache, variant="down", setting="ipudp")
    out = {}
    for c in calls:
        fps = Q.shift_labels(c.fps, 1)
        on, en, _, bs = Q.detect_events_ext(fps)
        out[c.call_id] = dict(on=on, v=Q.valid_mask_recover(fps, on, en, bs))
    return out


def curve_arrays(sc, lab, ids):
    """Per-call matrices over a threshold grid of this method's own scores: events, hours, warned >= 3 s, FA."""
    allv = np.concatenate([sc[c][lab[c]["v"]] for c in ids])
    thr = np.unique(np.quantile(allv, np.r_[np.linspace(0.0, 0.98, N_THR - 30), np.linspace(0.981, 0.9999, 30)]))
    thr = np.r_[thr, np.inf]
    E = np.array([len(lab[c]["on"]) for c in ids], float)
    HR = np.array([lab[c]["v"].sum() / 3600.0 for c in ids])
    D3 = np.zeros((len(ids), len(thr)))
    FA = np.zeros((len(ids), len(thr)))
    for i, c in enumerate(ids):
        for j, t in enumerate(thr):
            p = Q.score_call(Q.alarm_list(sc[c], t), lab[c]["on"], lab[c]["v"], 1)
            D3[i, j], FA[i, j] = p["warned_dw3"], Q.false_alarms(p)
    return E, HR, D3, FA


def curve_metrics(E, HR, D3, FA, W):
    ev, hr = W @ E, W @ HR
    share = (W @ D3) / ev[:, None]
    fa = (W @ FA) / hr[:, None]
    at = np.stack([np.where(fa <= b, share, 0.0).max(axis=1) for b in GRID], axis=1)
    out = {f"share_at{b}": at[:, np.flatnonzero(GRID == b)[0]] for b in BUDGETS}
    out["pauc20"] = at.mean(axis=1)
    return out


def curves(a):
    sets = []          # (app, draw, label, scores dict), label = "<method>" or "transfer:<cond>"
    for app in ("meet", "teams"):
        for r in range(a.draws):
            d = pickle.load(open(OUT / f"scores_{app}_draw{r}.pkl", "rb"))
            assert all(d["check"].values()), (app, r, d["check"])
            for m, s in d["scores"].items():
                sets.append((app, r, m, s))
    for r in range(a.draws):
        st = pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"]
        for T in ("meet", "teams"):
            for cond, s in st[(T, "scores")].items():
                sets.append((T, r, f"transfer:{cond}", s))
    lab = {app: labels(a.manifest, a.cache, app) for app in ("meet", "teams")}
    res = {}
    for app, r, m, s in sets:
        ids = sorted(s)
        W = cv.boot_weights(ids, a.boot)
        A = curve_arrays(s, lab[app], ids)
        pt = curve_metrics(*A, np.ones((1, len(ids))))
        bs = curve_metrics(*A, W)
        res[(app, r, m)] = (ids, {k: (float(pt[k][0]), bs[k]) for k in METRICS})
        print(f"{app} draw {r} {m}: " + "  ".join(f"{k} {pt[k][0]:.3f}" for k in METRICS), flush=True)
    with open(OUT / "curves.pkl", "wb") as fh:
        pickle.dump(res, fh)
    methods = sorted({m for _, _, m in res})
    rows, prow = [], []
    for app in ("meet", "teams"):
        for m in methods:
            if (app, 0, m) not in res:
                continue
            R = [res[(app, r, m)][1] for r in range(a.draws)]
            row = dict(app=app, method=m, draws=a.draws)
            for k in METRICS:
                pts = np.array([x[k][0] for x in R])
                lo, hi = cv.ci(np.nanmean(np.stack([x[k][1] for x in R]), axis=0))
                row.update({k: pts.mean(), f"{k}_min": pts.min(), f"{k}_max": pts.max(), f"{k}_lo": lo, f"{k}_hi": hi})
            rows.append(row)
        pairs = [("H3 RTP - IP/UDP", "random_forest|rtp", "random_forest|ipudp"),
                 ("H2 model - traffic", "random_forest|ipudp", "traffic_change"),
                 ("model - telemetry_rf", "random_forest|ipudp", "telemetry_rf"),
                 ("model - telemetry_rf_d0", "random_forest|ipudp", "telemetry_rf_d0"),
                 ("transfer - in-app", "transfer:transfer", "transfer:in-app"),
                 ("pooled - in-app", "transfer:pooled", "transfer:in-app")]
        for name, ma, mb in pairs:
            Ra = [res[(app, r, ma)] for r in range(a.draws)]
            Rb = [res[(app, r, mb)] for r in range(a.draws)]
            assert all(x[0] == y[0] for x, y in zip(Ra, Rb)), "different call sets"
            row = dict(app=app, comparison=name, a=ma, b=mb, draws=a.draws)
            for k in METRICS:
                pts = np.array([x[1][k][0] - y[1][k][0] for x, y in zip(Ra, Rb)])
                lo, hi = cv.ci(np.nanmean(np.stack([x[1][k][1] - y[1][k][1] for x, y in zip(Ra, Rb)]), axis=0))
                row.update({k: pts.mean(), f"{k}_min": pts.min(), f"{k}_max": pts.max(), f"{k}_lo": lo, f"{k}_hi": hi})
            prow.append(row)
    S, P = pd.DataFrame(rows), pd.DataFrame(prow)
    S.to_csv(OUT / "matched_fa.csv", index=False)
    P.to_csv(OUT / "matched_fa_pairwise.csv", index=False)
    (OUT / "matched_fa_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), budgets=BUDGETS, pauc_grid=[float(GRID[0]), float(GRID[-1]), 0.5], n_thresholds=N_THR,
        note="oracle operating points (threshold swept on test scores); supplementary to the validation-budget "
             "results")), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(S[["app", "method"] + [c for k in METRICS for c in (k, f"{k}_lo", f"{k}_hi")]].round(3).to_string(index=False))
    print(P[["app", "comparison"] + [c for k in METRICS for c in (k, f"{k}_lo", f"{k}_hi")]].round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--cache")
    ap.add_argument("--app", default="meet", choices=["meet", "teams"])
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--scores", action="store_true")
    ap.add_argument("--curves", action="store_true")
    a = ap.parse_args()
    assert a.manifest and a.cache, "--manifest and --cache are required"
    if a.scores:
        scores(a)
    elif a.curves:
        curves(a)
    else:
        ap.error("--scores or --curves")


if __name__ == "__main__":
    main()
