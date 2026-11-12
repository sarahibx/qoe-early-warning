"""Feature importance by feature family, Meet (default) h = 1, random forest and gradient boosting.

Two measurements, both on pooled out-of-fold predictions under the same folds/threshold rule/scoring as
05_cv_eval.py (repeat 0 folds, seed 2000):
  * permutation: the model trained on all features; at test time the columns of one family are permuted
    jointly across the test fold's rows (validation scores, and therefore the valF1 threshold, untouched).
  * drop-family retrain: the model retrained without that family's columns (threshold re-picked on validation).
Reported per family: event-F1 at the valF1 threshold and recall at 20 false alarms/h, each with the paired
bootstrap difference vs the full model (same resamples).

Usage: python 09_feature_importance.py --manifest manifest.csv --cache <dir> [--app meet] [--h 1]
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


def family(col):
    if col.startswith("up_"):
        return "uplink"
    if col.startswith("len_"):
        return "packet size"
    if col.startswith("iat_"):
        return "inter-arrival"
    if col.startswith("bursts"):
        return "bursts"
    if col.startswith(("pkts", "bytes")) or col == "silent":
        return "rate (pkts/bytes)"
    return "other"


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
    ap.add_argument("--app", default="meet")
    ap.add_argument("--h", type=int, default=1)
    Q.add_variant_args(ap)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--draw", type=int, default=0, help="fold draw r: folds seeded 2000 + r, permutations 7 + r")
    Q.add_protocol_args(ap)
    a = ap.parse_args()
    a.protocol = Q.protocol_from_args(a)
    out = Path(a.out)
    sfx = f"_draw{a.draw}" if a.draw else ""
    base, cols, Y, _ = H.load_base(a.manifest, [a.app], a.cache, variant=a.variant, shift=a.label_shift)
    cids = list(base)
    fold_of = H.folds_for(cids, base, seed=2000 + a.draw)
    order = [c for k in range(H.K) for c in cids if fold_of[c] == k]
    fams = {}
    for j, c in enumerate(cols):
        fams.setdefault(family(c), []).append(j)
    print({f: len(j) for f, j in fams.items()}, flush=True)
    h = a.h
    rng = np.random.default_rng(7 + a.draw)
    variants = ["full"] + [f"perm:{f}" for f in fams] + [f"drop:{f}" for f in fams]
    parts = {(m, v): [] for m in ("random_forest", "hgb") for v in variants}
    oof = {(m, v): {} for m in ("random_forest", "hgb") for v in variants}
    parts20 = {key: [] for key in parts}      # fa20 rule: threshold chosen on validation (recall at 20 FA/h)

    def add(key, sc, va, te):
        res = H.score_fold(sc, base, va, te, h, rules=("valF1", "fa20"))
        parts[key] += res["valF1"]
        parts20[key] += res["fa20"]
    for k in range(H.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % H.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % H.K)]
        Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
        ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
        vt = va + te
        Xvt = np.concatenate([base[c]["X"] for c in vt])
        cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
        nva = sum(base[c]["n"] for c in va)
        for m in ("random_forest", "hgb"):
            mdl = model(m).fit(Xtr, ytr)
            p_full = mdl.predict_proba(Xvt)[:, 1]
            sc = dict(zip(vt, np.split(p_full, cuts)))
            add((m, "full"), sc, va, te)
            for c in te:
                oof[(m, "full")][c] = sc[c]
            for f, jj in fams.items():
                # permutation (test rows only; validation rows and threshold unchanged)
                Xp = Xvt.copy()
                perm = nva + rng.permutation(len(Xvt) - nva)
                Xp[nva:, jj] = Xvt[perm][:, jj]
                pp = mdl.predict_proba(Xp)[:, 1]
                pp[:nva] = p_full[:nva]
                scp = dict(zip(vt, np.split(pp, cuts)))
                add((m, f"perm:{f}"), scp, va, te)
                for c in te:
                    oof[(m, f"perm:{f}")][c] = scp[c]
                # drop-family retrain
                keep = [j for j in range(len(cols)) if j not in jj]
                md = model(m).fit(Xtr[:, keep], ytr)
                pd_ = md.predict_proba(Xvt[:, keep])[:, 1]
                scd = dict(zip(vt, np.split(pd_, cuts)))
                add((m, f"drop:{f}"), scd, va, te)
                for c in te:
                    oof[(m, f"drop:{f}")][c] = scd[c]
        print(f"fold {k + 1}/{H.K} done", flush=True)

    rows, store = [], {}
    for (m, v), pl in parts.items():
        s = H.summarise(pl, a.boot, store, (m, v))
        b20 = H.budget_summary(parts20[(m, v)], a.boot, store, (m, v))
        pt, bs = H.curve_recall(oof[(m, v)], base, cids, h, a.boot)
        rows.append(dict(model=m, variant=v, f1=s["f1"], f1_lo=s["f1_lo"], f1_hi=s["f1_hi"], recall=s["recall"],
                         fa_per_hour=s["fa_per_hour"], **b20, oracle_recall_at20=pt[20],
                         oracle_recall_at20_lo=H.ci(bs[20])[0], oracle_recall_at20_hi=H.ci(bs[20])[1]))
    df = pd.DataFrame(rows)
    for i, r in df.iterrows():
        fu = store[(r.model, "full")]
        me = store[(r.model, r.variant)]
        d = fu["f1"] - me["f1"]
        df.loc[i, "f1_drop"] = df[(df.model == r.model) & (df.variant == "full")].f1.iloc[0] - r.f1
        df.loc[i, "f1_drop_lo"], df.loc[i, "f1_drop_hi"] = H.ci(d)
        d2 = fu["r20"] - me["r20"]
        df.loc[i, "r20_drop"] = fu["r20_pt"] - me["r20_pt"]
        df.loc[i, "r20_drop_lo"], df.loc[i, "r20_drop_hi"] = H.ci(d2)
    df["n_features"] = [len(cols) if v == "full" else (len(fams[v.split(":")[1]]) if v.startswith("perm") else
                                                        len(cols) - len(fams[v.split(":")[1]])) for v in df.variant]
    tag = f"in_lab_{a.app}_h{h}{sfx}"
    df.to_csv(out / f"featimp_{tag}.csv", index=False)
    ds = H.draw_stats(parts, order, a.boot)
    ds20 = H.draw_stats(parts20, order, a.boot)
    for key in parts:
        ds[key]["recall_at20"], ds[key]["fa_at20"] = ds20[key]["recall"], ds20[key]["fa_per_hour"]
        pt, bs = H.curve_recall(oof[key], base, sorted(cids), h, a.boot)
        ds[key]["oracle_recall_at20"] = (pt[20], np.asarray(bs[20], float))
    (out / "draws").mkdir(parents=True, exist_ok=True)
    with open(out / "draws" / f"featimp_{a.app}_h{h}_draw{a.draw}.pkl", "wb") as f:
        pickle.dump(dict(stats=ds, n_features={v: int(n) for v, n in zip(df.variant, df.n_features)}), f)
    (out / f"featimp_{tag}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), families={f: [cols[j] for j in jj] for f, jj in fams.items()}, fold_seed=2000 + a.draw,
        permutation_seed=7 + a.draw, n_calls=len(cids), n_onsets=int(sum(len(base[c]["on"]) for c in cids)))), indent=2, default=str))
    pd.set_option("display.width", 220)
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
