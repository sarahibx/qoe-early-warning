"""Meet <-> Teams transfer and a pooled Meet+Teams model (PROTOCOL_V2.md section 9, run 4; design in
docs/NEXT_STEPS_PLAN.md step 4). IP/UDP setting, received label, shift +1, RTP-eligible calls, random forest, h = 1.

Folds are built over the UNION of Meet and Teams impairment profiles (a profile's calls of both apps share a fold;
onsets of the target app balanced; seed 2000 + draw), so no target test call shares a profile with a training or
validation call (asserted). Per target app T (S = the other app), on the same test calls:
  in-app    train T,     validate T,     test T
  transfer  train S,     validate S,     test T     (no target labels used for training or the threshold)
  pooled    train S + T, validate S + T, test T
Rules fa10 (primary; the budget is met on the validation calls, the FA/h reached on the target is reported) and valF1.
Metrics: share of onsets warned >= 3 s, recall, F1, FA/h; bootstrap over the target's calls sorted by id (the
main-grid resamples), so condition - in-app differences are paired and draws can be averaged (--combine).

Usage (from v2/):
  python 34_transfer.py --manifest ../manifest.csv --cache <dir> --draw 0
  python 34_transfer.py --combine [--draws 5]
Outputs: results/transfer/transfer_draw<r>.pkl (+ _meta.json); --combine: results/transfer/transfer.csv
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
OUT = Path("results/transfer")
RULES = ("fa10", "valF1")
CONDS = ("in-app", "transfer", "pooled")
METRICS = ("share_ge3", "recall", "f1", "fa_per_hour")
APPS = ("meet", "teams")


def rf():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=0)


def build(manifest, cache):
    Q.set_protocol(label="received", window="corrected", setting="ipudp")
    man = Q.read_manifest(manifest)
    man = man[man.app.isin(APPS) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, _ = Q.load_all(man, cache, variant="down", setting="ipudp")
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    calls = [c for c in calls if c.call_id in ok]
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base = {}
    for c in calls:
        assert [x for x in c.X.columns if not x.startswith("rtp_")] == cols
        fps = Q.shift_labels(c.fps, 1)
        on, en, _, bs = Q.detect_events_ext(fps)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=Q.valid_mask_recover(fps, on, en, bs), on=on,
                               n=len(c.fps), key=key_of[c.call_id], app=c.app)
    return base


def arrays(parts_of, ids):
    P = [parts_of[c] for c in ids]
    return dict(ev=np.array([p["events"] for p in P], float), tp=np.array([p["warned"] for p in P], float),
                dw3=np.array([p["warned_dw3"] for p in P], float), fp=np.array([Q.false_alarms(p) for p in P], float),
                hr=np.array([p["hours"] for p in P], float))


def metrics(A, W):
    EV, TP, D3, FP, HR = (W @ A[k] for k in ("ev", "tp", "dw3", "fp", "hr"))
    with np.errstate(all="ignore"):
        return dict(share_ge3=D3 / EV, recall=TP / EV, f1=2 * TP / (2 * TP + FP + (EV - TP)), fa_per_hour=FP / HR)


def run(a):
    base = build(a.manifest, a.cache)
    h = 1
    Y = {c: Q.make_targets(d["n"], d["on"], h, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in APPS}
    prof = {app: {base[c]["key"] for c in ids[app]} for app in APPS}
    naive = {f"{s}->{t}": int(sum(base[c]["key"] in prof[s] for c in ids[t])) for s, t in (("meet", "teams"),
                                                                                           ("teams", "meet"))}
    print("target calls whose profile also occurs in the source app:", naive, flush=True)
    stats, meta_folds = {}, {}
    for T in APPS:
        S = "teams" if T == "meet" else "meet"
        allc = ids["meet"] + ids["teams"]
        fold_of = H.folds_for(allc, base, seed=2000 + a.draw, balance_ids=ids[T])
        meta_folds[T] = [dict(target_calls=sum(fold_of[c] == k for c in ids[T]),
                              target_onsets=int(sum(len(base[c]["on"]) for c in ids[T] if fold_of[c] == k)))
                         for k in range(cv.K)]
        print(T, meta_folds[T], flush=True)
        src = {"in-app": ids[T], "transfer": ids[S], "pooled": ids[T] + ids[S]}
        parts = {(cond, r): {} for cond in CONDS for r in RULES}
        scores = {cond: {} for cond in CONDS}           # test-call scores, for matched-FA curves (36_matched_fa.py)
        for k in range(cv.K):
            te = [c for c in ids[T] if fold_of[c] == k]
            leak = {base[c]["key"] for c in te}
            for cond in CONDS:
                tr = [c for c in src[cond] if fold_of[c] not in (k, (k + 1) % cv.K)]
                va = [c for c in src[cond] if fold_of[c] == (k + 1) % cv.K]
                assert not any(base[c]["key"] in leak for c in tr + va), "profile leak"
                vt = va + te
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                m = rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                             np.concatenate([Y[c][base[c]["v"]] for c in tr]))
                sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))
                thr = H.fold_thresholds(sc, base, va, h, rules=RULES)
                for c in te:
                    scores[cond][c] = sc[c].astype(np.float32)
                for r in RULES:
                    for c in te:
                        parts[(cond, r)][c] = Q.score_call(Q.alarm_list(sc[c], thr[r]), base[c]["on"], base[c]["v"], h)
            print(f"  {T} fold {k + 1}/{cv.K} done", flush=True)
        srt = sorted(ids[T])
        W = cv.boot_weights(srt, a.boot)
        one = np.ones((1, len(srt)))
        for key, pc in parts.items():
            A = arrays(pc, srt)
            pt, bs = metrics(A, one), metrics(A, W)
            stats[(T,) + key] = {mn: (float(pt[mn][0]), bs[mn]) for mn in METRICS}
            stats[(T,) + key]["counts"] = dict(events=int(A["ev"].sum()), warned=int(A["tp"].sum()),
                                               warned_dw3=int(A["dw3"].sum()), false_alarms=int(A["fp"].sum()))
        stats[(T, "order")] = srt
        stats[(T, "scores")] = scores
        stats[(T, "parts")] = {key: dict(pc) for key, pc in parts.items()}   # per-call results (43_cluster_bootstrap)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"transfer_draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(dict(stats=stats, draw=a.draw), fh)
    (OUT / f"transfer_draw{a.draw}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), naive_overlap=naive, folds=meta_folds, fold_seed=2000 + a.draw,
        counts={f"{k[0]}|{k[1]}|{k[2]}": v["counts"] for k, v in stats.items() if len(k) == 3 and "counts" in v})),
        indent=2, default=str))
    for T in APPS:
        for cond in CONDS:
            s = stats[(T, cond, "fa10")]
            print(f"{T:5s} {cond:8s} share_ge3 {s['share_ge3'][0]:.3f}  recall {s['recall'][0]:.3f}  "
                  f"F1 {s['f1'][0]:.3f}  FA/h {s['fa_per_hour'][0]:.1f}", flush=True)


def combine(a):
    D = [pickle.load(open(OUT / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in range(a.draws)]
    rows = []
    for T in APPS:
        assert all(d[(T, "order")] == D[0][(T, "order")] for d in D)
        for cond in CONDS:
            for r in RULES:
                row = dict(target=T, condition=cond, rule=r, draws=a.draws)
                for mn in METRICS:
                    pts = np.array([d[(T, cond, r)][mn][0] for d in D])
                    lo, hi = cv.ci(np.nanmean(np.stack([d[(T, cond, r)][mn][1] for d in D]), axis=0))
                    row.update({mn: pts.mean(), f"{mn}_min": pts.min(), f"{mn}_max": pts.max(),
                                f"{mn}_lo": lo, f"{mn}_hi": hi})
                    if cond != "in-app":
                        dp = np.array([d[(T, cond, r)][mn][0] - d[(T, "in-app", r)][mn][0] for d in D])
                        lo, hi = cv.ci(np.nanmean(np.stack([d[(T, cond, r)][mn][1] - d[(T, "in-app", r)][mn][1]
                                                            for d in D]), axis=0))
                        row.update({f"{mn}_vs_inapp": dp.mean(), f"{mn}_vs_inapp_lo": lo, f"{mn}_vs_inapp_hi": hi})
                rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "transfer.csv", index=False)
    pd.set_option("display.width", 250)
    print(df[["target", "condition", "rule", "share_ge3", "share_ge3_vs_inapp", "share_ge3_vs_inapp_lo",
              "share_ge3_vs_inapp_hi", "recall", "f1", "f1_vs_inapp", "f1_vs_inapp_lo", "f1_vs_inapp_hi",
              "fa_per_hour", "fa_per_hour_min", "fa_per_hour_max"]].round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--cache")
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--draws", type=int, default=5)
    a = ap.parse_args()
    if a.combine:
        combine(a)
    else:
        assert a.manifest and a.cache, "--manifest and --cache are required"
        run(a)


if __name__ == "__main__":
    main()
