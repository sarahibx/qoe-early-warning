"""Score store for the final-report experiments (docs/FINAL_EXPERIMENTS_PROTOCOL.md, Batch 1 onward).

Re-runs the main grid of 05_cv_eval.py for the random forest, the traffic-change rule and random scores, with the
same calls, folds (seed 2000 + draw), random scores, training rows, targets and model settings, and SAVES the scores
of every validation and test call per fold, plus validation-chosen thresholds for the budgets 1, 2, 5, 10, 20 FA/h and
valF1. Later analyses (operating curve, negative controls, decline-start scoring, error analysis) read these scores
instead of retraining. The fa5 / fa10 / fa20 thresholds must reproduce the main grid's per-call results exactly;
--verify checks this against results/main/*_parts.pkl.

--shuffle (negative control T3a): in every training fold the onset lists are permuted across the training calls
(seed 3000 + 10 x draw + fold); targets are rebuilt from the received onsets; validation and test keep true labels.

Usage (from v2/):
  python 42_score_store.py --app meet --setting ipudp --draw 0 --cache <dir> [--horizons 1 3 5] [--shuffle] [--verify]
Output: results/final/scores/<app>_<setting>[_shuffle]_draw<r>.pkl (+ _meta.json)
"""
import argparse
import importlib.util
import json
import pickle
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import qoe_common as Q

warnings.filterwarnings("ignore")
_spec = importlib.util.spec_from_file_location("cv05", Path(__file__).with_name("05_cv_eval.py"))
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)

OUT = Path("results/final/scores")
BUDGETS = (1, 2, 5, 10, 20)
RF_SETTINGS = dict(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample", n_jobs=-1, random_state=0)


def rf():
    return RandomForestClassifier(**RF_SETTINGS)


def load_app(app, setting, cache, manifest="../manifest.csv", shift=1):
    """Calls, labels and masks exactly as 05_cv_eval.py (RTP-eligible call set, recover mask)."""
    Q.set_protocol(label="received", window="corrected", wmax=10, setting=setting)
    man = Q.read_manifest(manifest)
    man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, fails = Q.load_all(man, cache, with_rtp=False, variant="down")
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    calls = [c for c in calls if c.call_id in ok]
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = list(calls[0].X.columns) if setting == "rtp" else [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base, ge = {}, {}
    for c in calls:
        fps = Q.shift_labels(c.fps, shift)
        on, en, _, bs = Q.detect_events_ext(fps)
        v = Q.valid_mask_recover(fps, on, en, bs)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=v, on=on, en=en, bases=bs, fps=fps, n=len(c.fps),
                               br=c.X["bytes_rel10"].to_numpy(float), key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    return base, ge, [c.call_id for c in calls], cols


def thresholds(scores, base, va, h):
    vs, vv, vo = [scores[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
    rows = cv.val_table(vs, vv, vo, h, cv.cands(vs, vv))
    thr = {f"fa{b}": cv.budget_thr(rows, b) for b in BUDGETS}
    thr["valF1"] = Q.pick_threshold(vs, vv, vo, h)
    met = {f"fa{b}": any(not np.isnan(r[1]) and r[1] <= b for r in rows) for b in BUDGETS}
    return thr, met


def run(a):
    t_start = time.time()
    base, ge, cids, cols = load_app(a.app, a.setting, a.cache)
    hs = tuple(a.horizons)
    Y = {h: {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids} for h in hs}
    rng = np.random.default_rng(2000 + a.draw)                     # same stream as 05_cv_eval.run_repeat
    folds = cv.make_folds(ge, rng, cv.K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    rsc = {c: rng.random(base[c]["n"]) for c in cids}
    tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in cids}
    store = dict(app=a.app, setting=a.setting, draw=a.draw, shuffle=a.shuffle, horizons=list(hs), cids=cids,
                 fold_of=fold_of, folds={})
    methods = ["random_forest"] if a.shuffle else ["random_forest", "traffic_change", "random"]
    for k in range(cv.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
        fk = dict(te=te, va=va, tr=tr, scores={}, thr={}, budget_met={})
        donor = None
        if a.shuffle:
            perm = np.random.default_rng(3000 + 10 * a.draw + k).permutation(len(tr))
            donor = {c: tr[perm[i]] for i, c in enumerate(tr)}
            fk["donor"] = donor
        vt = va + te
        cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
        Xall = np.concatenate([base[c]["X"] for c in vt])
        for h in hs:
            if a.shuffle:
                ytr = []
                for c in tr:
                    on_d = np.array([t for t in base[donor[c]]["on"] if t < base[c]["n"]], int)
                    ytr.append(Q.make_targets(base[c]["n"], on_d, h, Q.LEAD_MAX_S)[base[c]["v"]])
                ytr = np.concatenate(ytr)
            else:
                ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
            m = rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]), ytr)
            sc = {"random_forest": dict(zip(vt, np.split(m.predict_proba(Xall)[:, 1], cuts)))}
            if not a.shuffle:
                sc["traffic_change"], sc["random"] = tcs, rsc
            for meth in methods:
                thr, met = thresholds(sc[meth], base, va, h)
                fk["thr"][(meth, h)], fk["budget_met"][(meth, h)] = thr, met
                fk["scores"][(meth, h)] = {c: np.asarray(sc[meth][c], np.float32) for c in vt}
        store["folds"][k] = fk
        print(f"  {a.app} {a.setting} draw {a.draw}{' shuffle' if a.shuffle else ''}: fold {k + 1}/{cv.K} done",
              flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"{a.app}_{a.setting}{'_shuffle' if a.shuffle else ''}_draw{a.draw}"
    with open(OUT / f"{tag}.pkl", "wb") as fh:
        pickle.dump(store, fh)
    wall = time.time() - t_start
    (OUT / f"{tag}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), seeds=dict(folds_and_random_scores=2000 + a.draw,
                                 shuffle=[3000 + 10 * a.draw + k for k in range(cv.K)] if a.shuffle else None),
        model=dict(random_forest=RF_SETTINGS), features=len(cols), calls=len(cids),
        onsets=int(sum(len(base[c]["on"]) for c in cids)), budgets=list(BUDGETS), wall_clock_s=round(wall, 1))),
        indent=2, default=str))
    print(f"saved {tag} ({wall:.0f} s)", flush=True)
    if a.verify:
        verify(store, base, a)


def verify(store, base, a):
    """fa5 / fa10 / fa20 alarms of the stored scores must reproduce the main grid's per-call parts."""
    tagm = {"ipudp": "rtpcalls", "rtp": "rtp"}[a.setting]
    with open(Path("results/main") / f"cv_in_lab_{a.app}_shift1_{tagm}_draw{a.draw}_parts.pkl", "rb") as fh:
        main = pickle.load(fh)
    pos = {c: i for i, c in enumerate(main["order"])}
    bad = n = 0
    for k, fk in store["folds"].items():
        for (meth, h), thr in fk["thr"].items():
            for rule in ("fa5", "fa10", "fa20", "valF1"):
                ref = main["parts"][rule][(meth, h)]
                for c in fk["te"]:
                    p = Q.score_call(Q.alarm_list(fk["scores"][(meth, h)][c], thr[rule]), base[c]["on"],
                                     base[c]["v"], h)
                    r = ref[pos[c]]
                    n += 1
                    if (p["alarm_times"], p["warned_dw3"], p["false_alarms"]) != \
                            (r["alarm_times"], r["warned_dw3"], r["false_alarms"]):
                        bad += 1
    print(f"verify vs main grid: {n - bad}/{n} per-call results identical", flush=True)
    assert bad == 0, "score store does not reproduce the main grid"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, choices=["meet", "teams", "webex"])
    ap.add_argument("--setting", default="ipudp", choices=["ipudp", "rtp"])
    ap.add_argument("--draw", type=int, required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--horizons", nargs="+", type=int, default=[1, 3, 5])
    ap.add_argument("--shuffle", action="store_true")
    ap.add_argument("--verify", action="store_true")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
