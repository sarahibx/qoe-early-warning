"""S3 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 3): label-free threshold calibration within an application.

Primary setting (random forest, IP/UDP, h = 1), score store models. The labelled fa10 threshold (validation labels) is
replaced by a threshold set on the validation calls without their labels, by rate matching (R3, 57_labelfree_calibration
.rate_matched_threshold) to a target alarm rate:
  (i)   10 alarms per monitored hour;
  (ii)  the training-set alarm rate: alarms per monitored hour on the training calls at the threshold that meets
        10 FA/h on the training calls, from out-of-bag scores of the same forest (refitted with oob_score=True; its
        validation and test scores must equal the stored ones, asserted);
  (iii) secondary: that out-of-bag training threshold used directly (no validation calls at all).
Unlabelled calls: all validation calls, and subsets n_u in {5, 10, 20, 40} drawn with the R3 seeds (7000 + 100 x draw
+ 10 x repeat + fold, 4 repeats). The labelled fa10 condition must reproduce the score store (asserted).

Usage (from v2/): python 62_labelfree_inapp.py --draw 0 ; python 62_labelfree_inapp.py --combine
Outputs: results/final/s3/draw<r>.pkl ; --combine: results/final/s3_labelfree_inapp.csv, s3_labelfree_inapp_subsets.csv
"""
import argparse
import importlib.util
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import final_common as F
import qoe_common as Q

_spec = importlib.util.spec_from_file_location("r3", Path(__file__).with_name("57_labelfree_calibration.py"))
r3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r3)
s42, cv = F.s42, F.cv
OUT = F.OUT / "s3"
APPS = ("meet", "teams")
NUS, REPEATS = r3.NUS, r3.REPEATS


def run(a):
    t0 = time.time()
    out = {}
    for app in APPS:
        base, cids = F.load_base(app)
        store = F.load_store(app, draw=a.draw)
        ref = F.parts_for(store, base, "random_forest", 1, "fa10")
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        parts, info = {}, []
        for k, fk in store["folds"].items():
            te, va, tr = fk["te"], fk["va"], fk["tr"]
            m = RandomForestClassifier(**s42.RF_SETTINGS, oob_score=True).fit(
                np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]), np.concatenate([Y[c][base[c]["v"]] for c in tr]))
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))
            assert all(np.array_equal(sc[c].astype(np.float32), fk["scores"][("random_forest", 1)][c]) for c in vt), \
                f"{app} fold {k}: refitted forest differs from the score store"
            # out-of-bag scores on the training rows, ordinary scores on the training calls' masked rows
            oob = m.oob_decision_function_[:, 1]
            cut_tr = np.cumsum([base[c]["v"].sum() for c in tr])[:-1]
            sc_tr = {}
            for c, o in zip(tr, np.split(oob, cut_tr)):
                s = m.predict_proba(base[c]["X"])[:, 1]
                o = np.where(np.isfinite(o), o, s[base[c]["v"]])
                s[base[c]["v"]] = o
                sc_tr[c] = s
            thr_lab = fk["thr"][("random_forest", 1)]["fa10"]
            thr_oob = s42.thresholds(sc_tr, base, tr, 1)[0]["fa10"]
            r_train = r3.rate(sc_tr, tr, thr_oob, r3.mon_hours(base, tr))
            info.append(dict(fold=k, labelled_threshold=thr_lab, oob_threshold=thr_oob, train_alarm_rate=r_train))

            def score(t, key):
                for c in te:
                    parts.setdefault(key, {})[c] = Q.score_call(Q.alarm_list(sc[c], t), base[c]["on"], base[c]["v"], 1)
            score(thr_lab, ("labelled fa10", "all", 0))
            score(thr_oob, ("out-of-bag training threshold", "all", 0))
            for target, rr in (("10/h", 10.0), ("training rate", r_train)):
                score(r3.rate_matched_threshold(sc, base, va, rr), (f"label-free ({target})", "all", 0))
                for nu in NUS:
                    for rep in range(REPEATS):
                        rng = np.random.default_rng(7000 + 100 * a.draw + 10 * rep + k)
                        sub = [va[i] for i in rng.choice(len(va), nu, replace=False)]
                        score(r3.rate_matched_threshold(sc, base, sub, rr), (f"label-free ({target})", nu, rep))
            print(f"  {app} draw {a.draw} fold {k + 1}/{cv.K} ({time.time() - t0:.0f} s)", flush=True)
        bad = [c for c in cids if (parts[("labelled fa10", "all", 0)][c]["alarm_times"],
                                   parts[("labelled fa10", "all", 0)][c]["warned_dw3"]) !=
               (ref[c]["alarm_times"], ref[c]["warned_dw3"])]
        assert not bad, f"{app}: labelled fa10 does not reproduce the score store ({len(bad)} calls)"
        out[app] = dict(parts=parts, info=info)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "S3", t0, dict(
        draw=a.draw, n_unlabelled=list(NUS) + ["all"], subset_seed="7000 + 100 x draw + 10 x repeat + fold",
        folds={app: v["info"] for app, v in out.items()}))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    t0 = time.time()
    D = [pickle.load(open(OUT / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    rows, srows = [], []
    for app in APPS:
        _, ids = F.load_base(app)
        ids = sorted(ids)
        W = F.weights(len(ids))
        conds = ["labelled fa10", "label-free (10/h)", "label-free (training rate)", "out-of-bag training threshold"]
        R = {k: F.five_draw([d[app]["parts"][(k, "all", 0)] for d in D], ids, W) for k in conds}
        rates = [x["train_alarm_rate"] for d in D for x in d[app]["info"]]
        for k, x in R.items():
            row = dict(app=app, condition=k, unlabelled_calls="all validation calls" if k.startswith("label-free")
                       else ("none" if k.startswith("out-of-bag") else "validation calls with labels"))
            for mt in ("share_ge3", "recall", "fa_per_hour"):
                lo, hi = F.ci(x[mt][2])
                row.update({mt: x[mt][0], f"{mt}_lo": lo, f"{mt}_hi": hi})
            if k != "labelled fa10":
                for mt in ("share_ge3", "fa_per_hour"):
                    lo, hi = F.ci(x[mt][2] - R["labelled fa10"][mt][2])
                    row.update({f"{mt}_minus_labelled": x[mt][0] - R["labelled fa10"][mt][0],
                                f"{mt}_minus_labelled_lo": lo, f"{mt}_minus_labelled_hi": hi})
            rows.append(row)
        rows[-1]["note"] = (f"training-set alarm rate: median {np.median(rates):.1f}/h "
                            f"(range {min(rates):.1f}-{max(rates):.1f})")
        for target in ("10/h", "training rate"):
            for nu in NUS:
                vals = []
                for d in D:
                    for rep in range(REPEATS):
                        P = list(d[app]["parts"][(f"label-free ({target})", nu, rep)].values())
                        g = Q.aggregate(P)
                        vals.append((sum(p["warned_dw3"] for p in P) / g["events"], g["fa_per_hour"]))
                v = np.array(vals)
                srows.append(dict(app=app, target=target, n_unlabelled=nu, draws=len(v),
                                  share_ge3=v[:, 0].mean(), share_ge3_p10=np.percentile(v[:, 0], 10),
                                  share_ge3_p90=np.percentile(v[:, 0], 90), fa_per_hour=v[:, 1].mean(),
                                  fa_per_hour_p10=np.percentile(v[:, 1], 10), fa_per_hour_p90=np.percentile(v[:, 1], 90)))
    T, S = pd.DataFrame(rows), pd.DataFrame(srows)
    T.to_csv(F.OUT / "s3_labelfree_inapp.csv", index=False)
    S.to_csv(F.OUT / "s3_labelfree_inapp_subsets.csv", index=False)
    F.write_meta(F.OUT / "s3_labelfree_inapp_meta.json", "S3 combine", t0)
    pd.set_option("display.width", 250)
    print(T.drop(columns=[c for c in T.columns if c.startswith("recall")]).round(3).to_string(index=False))
    print(S.round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
