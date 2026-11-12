"""Meet <-> Teams transfer and a pooled Meet+Teams model, with impairment-profile leakage removed.

Every Teams profile is also used by a Meet call (and 293 of 300 Meet profiles by a Teams call), so
"train on all Meet, drop Teams test calls whose profile was in training" would remove every test call.
Instead folds are built over the UNION of Meet and Teams profiles (a profile's calls of both apps are in
the same fold; onsets of the target app balanced): for fold k, training = source-app calls in the three
training folds, threshold = valF1 on source-app calls in fold k+1 (no target labels used), test =
target-app calls in fold k. No test call shares a profile with any training call. The script prints how
many target calls a naive all-source training set would have removed.

Conditions per target app T (source S = the other app), same folds for all three:
  in-app   train T, validate T, test T
  transfer train S, validate S, test T
  pooled   train S+T, validate S+T, test T
Models: random forest, gradient boosting; h = 1, 3, 5. Paired bootstrap differences vs in-app.
Also writes per-call results (in-app, h=1) for splitting by impairment profile.

Usage: python 11_transfer.py --manifest manifest.csv --cache <dir>
"""
import argparse
import json
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

warnings.filterwarnings("ignore")
MODELS = ("random_forest", "hgb")
CONDS = ("in-app", "transfer", "pooled")


def model(name):
    if name == "random_forest":
        return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                      n_jobs=-1, random_state=0)
    return HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                          early_stopping=False, random_state=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--variant", choices=Q.VARIANTS, default="down")
    ap.add_argument("--shift-meet", type=int, default=0, help="label shift for Meet calls")
    ap.add_argument("--shift-teams", type=int, default=0, help="label shift for Teams calls")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--draw", type=int, default=0, help="fold draw r: union folds seeded 2000 + r")
    Q.add_protocol_args(ap)
    a = ap.parse_args()
    a.protocol = Q.protocol_from_args(a)
    out = Path(a.out)
    sfx = f"_draw{a.draw}" if a.draw else ""
    dstats = {}
    base, cols, Y, _ = H.load_base(a.manifest, ["meet", "teams"], a.cache, variant=a.variant,
                                   shift={"meet": a.shift_meet, "teams": a.shift_teams})
    ids = {app: [c for c in base if base[c]["app"] == app] for app in ("meet", "teams")}
    prof = {app: {base[c]["key"] for c in ids[app]} for app in ids}
    naive = {f"{s}->{t}": int(sum(base[c]["key"] in prof[s] for c in ids[t]))
             for s, t in (("meet", "teams"), ("teams", "meet"))}
    print("naive overlap (target calls whose profile appears in the source app):", naive, flush=True)
    rows, store, percall = [], {}, []
    meta_folds = {}
    for T in ("meet", "teams"):
        S = "teams" if T == "meet" else "meet"
        allc = ids["meet"] + ids["teams"]
        fold_of = H.folds_for(allc, base, seed=2000 + a.draw, balance_ids=ids[T])
        order = [c for k in range(H.K) for c in ids[T] if fold_of[c] == k]
        meta_folds[T] = {f"fold{k}": dict(target_calls=sum(fold_of[c] == k for c in ids[T]),
                                          target_onsets=int(sum(len(base[c]["on"]) for c in ids[T] if fold_of[c] == k)))
                         for k in range(H.K)}
        print(T, meta_folds[T], flush=True)
        src = {"in-app": ids[T], "transfer": ids[S], "pooled": ids[T] + ids[S]}
        parts = {(cond, m, h): [] for cond in CONDS for m in MODELS for h in H.HORIZONS}
        oof = {(cond, m, h): {} for cond in CONDS for m in MODELS for h in H.HORIZONS}
        parts20 = {key: [] for key in parts}  # fa20 rule on the source validation calls (recall at 20 FA/h)
        for k in range(H.K):
            te = [c for c in ids[T] if fold_of[c] == k]
            leak = {base[c]["key"] for c in te}
            for cond in CONDS:
                tr = [c for c in src[cond] if fold_of[c] not in (k, (k + 1) % H.K)]
                va = [c for c in src[cond] if fold_of[c] == (k + 1) % H.K]
                assert not any(base[c]["key"] in leak for c in tr + va), "profile leak"
                vt = va + te
                Xvt = np.concatenate([base[c]["X"] for c in vt])
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                for h in H.HORIZONS:
                    ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
                    for m in MODELS:
                        p = model(m).fit(Xtr, ytr).predict_proba(Xvt)[:, 1]
                        sc = dict(zip(vt, np.split(p, cuts)))
                        res = H.score_fold(sc, base, va, te, h, rules=("valF1", "fa20"))
                        pl = res["valF1"]
                        parts[(cond, m, h)] += pl
                        parts20[(cond, m, h)] += res["fa20"]
                        for c, pp in zip(te, pl):
                            oof[(cond, m, h)][c] = sc[c]
                            if cond == "in-app" and h == 1:
                                percall.append(dict(app=T, call_id=c, profile=base[c]["key"], model=m,
                                                    events=pp["events"], warned=pp["warned"],
                                                    false_alarms=Q.false_alarms(pp), deg_alarms=pp["deg_alarms"],
                                                    hours=pp["hours"], hours_all=pp["hours_all"]))
            print(f"  {T} fold {k + 1}/{H.K} done", flush=True)
        cids = ids[T]
        ds = H.draw_stats(parts, order, a.boot)
        ds20 = H.draw_stats(parts20, order, a.boot)
        for (cond, m, h) in parts:
            ds[(cond, m, h)]["recall_at20"] = ds20[(cond, m, h)]["recall"]      # threshold on validation
            ds[(cond, m, h)]["fa_at20"] = ds20[(cond, m, h)]["fa_per_hour"]     # FA/h reached on test
            pt, bs = H.curve_recall(oof[(cond, m, h)], base, sorted(cids), h, a.boot)
            ds[(cond, m, h)]["oracle_recall_at20"] = (pt[20], np.asarray(bs[20], float))
            dstats[(T, cond, m, h)] = ds[(cond, m, h)]
        for (cond, m, h), pl in parts.items():
            s = H.summarise(pl, a.boot, store, (T, cond, m, h))
            b20 = H.budget_summary(parts20[(cond, m, h)], a.boot, store, (T, cond, m, h))
            pt, bs = H.curve_recall(oof[(cond, m, h)], base, cids, h, a.boot)
            rows.append(dict(target=T, condition=cond, model=m, h=h, events=s["events"], warned=s["warned"],
                             false_alarms=s["false_alarms"], deg_alarms=s["deg_alarms"], recall=s["recall"],
                             f1=s["f1"], f1_lo=s["f1_lo"], f1_hi=s["f1_hi"], fa_per_hour=s["fa_per_hour"],
                             fa_per_hour_strict=s["fa_per_hour_strict"], **b20, oracle_recall_at20=pt[20],
                             oracle_recall_at20_lo=H.ci(bs[20])[0], oracle_recall_at20_hi=H.ci(bs[20])[1]))
    df = pd.DataFrame(rows)
    for i, r in df.iterrows():
        ref = store[(r.target, "in-app", r.model, r.h)]
        me = store[(r.target, r.condition, r.model, r.h)]
        base_row = df[(df.target == r.target) & (df.condition == "in-app") & (df.model == r.model) & (df.h == r.h)].iloc[0]
        df.loc[i, "f1_vs_inapp"] = r.f1 - base_row.f1
        df.loc[i, "f1_vs_inapp_lo"], df.loc[i, "f1_vs_inapp_hi"] = H.ci(me["f1"] - ref["f1"])
        df.loc[i, "r20_vs_inapp"] = me["r20_pt"] - ref["r20_pt"]
        df.loc[i, "r20_vs_inapp_lo"], df.loc[i, "r20_vs_inapp_hi"] = H.ci(me["r20"] - ref["r20"])
    df.to_csv(out / f"transfer{sfx}.csv", index=False)
    pd.DataFrame(percall).to_csv(out / f"percall_inapp_h1{sfx}.csv", index=False)
    (out / "draws").mkdir(parents=True, exist_ok=True)
    with open(out / "draws" / f"transfer_draw{a.draw}.pkl", "wb") as f:
        pickle.dump(dict(stats=dstats), f)
    (out / f"transfer{sfx}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), naive_overlap_removed=naive, removed_with_union_folds=0, folds=meta_folds,
        fold_seed=2000 + a.draw)), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(df.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
