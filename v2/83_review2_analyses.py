"""Round 9 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (post hoc, prompted by a second review of the revised draft).

Z1  threshold rule with a zero-alarm option: the registered rule plus one candidate above every score (no alarm), so a
    method that meets the budget with no candidate stays silent instead of using the highest candidate. Audit of where
    the registered rule fell back, and recomputation of the affected cells.
Z2  call age kept, traffic swapped: each test call receives the random forest's test scores of another call of the same
    test fold (different profile / block, at least as long), truncated to its length; 20 donor assignments per draw.
Z3  testbed bootstrap block size: blocks of 50, 100 (registered), 200 call numbers and calls as units.

Usage (from v2/):
  python 83_review2_analyses.py --testbed   # rebuild testbed validation tables (about 25 min)
  python 83_review2_analyses.py --t6        # refit CUSUM and GRU with validation tables (about 6 min)
  python 83_review2_analyses.py --summary
Outputs: results/final/z1_fallback_audit.csv, z1_zero_alarm.csv, z2_swap.csv, z3_block_size.csv, z_review2_meta.json;
refit parts in results/final/z1/ (not in git) and <cache>_x1s2/z1_testbed_draw<r>.pkl
"""
import argparse
import importlib.util
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


t78 = _load("t78", "78_testbed_warning.py")
t82 = _load("t82", "82_review_analyses.py")
t48 = _load("t48", "48_temporal_baselines.py")
s42, cv = F.s42, F.cv

H = 1
APPS = ("meet", "teams")
Z1DIR = F.OUT / "z1"
N_SWAP = 20
FIELDS = ("events", "warned", "warned_dw3", "warned_dw5", "false_alarms", "alarms", "hours")
LABEL = {"rf_ipudp": "random forest, IP/UDP", "rule": "byte-rate rule", "random": "random alarms",
         "age": "call age only", "cusum": "CUSUM", "gru": "GRU", "nowcast": "detect the present, then alarm"}


def zero_thr(rows, b):
    """Zero-alarm rule: the registered rule if some candidate meets b, else +inf (no alarm)."""
    ok = [r for r in rows if not np.isnan(r[1]) and r[1] <= b]
    return cv.budget_thr(rows, b) if ok else np.inf


def met(rows, b):
    return any(not np.isnan(r[1]) and r[1] <= b for r in rows)


# ------------------------------------------------------------------------------------------------ rebuild stages
def testbed_stage():
    base, ids = t82.testbed_base()
    ge = {}
    for c in ids:
        ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
    for r in F.DRAWS:
        f = t78.PARTS / f"z1_testbed_draw{r}.pkl"
        if f.exists():
            continue
        t0 = time.time()
        ref = pickle.loads((t78.PARTS / f"review_draw{r}.pkl").read_bytes())
        rng = np.random.default_rng(2000 + r)                       # the stream of 78_testbed_warning.run_cond
        folds = cv.make_folds(ge, rng, cv.K)
        k_of = {g: i for i, fo in enumerate(folds) for g in fo}
        fold_of = {c: k_of[base[c]["key"]] for c in ids}
        assert fold_of == ref["fold_of"]
        rsc = {c: rng.random(base[c]["n"]) for c in ids}
        tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in ids}
        out = dict(draw=r, folds={}, thr_mismatch=0)
        for k in range(cv.K):
            te = [c for c in ids if fold_of[c] == k]
            va = [c for c in ids if fold_of[c] == (k + 1) % cv.K]
            tr = [c for c in ids if fold_of[c] not in (k, (k + 1) % cv.K)]
            ytr = np.concatenate([Q.make_targets(base[c]["n"], base[c]["on"], H, Q.LEAD_MAX_S)[base[c]["v"]]
                                  for c in tr])
            sc = {"random": rsc, "rule": tcs}
            m = s42.rf().fit(np.concatenate([base[c]["X"]["ipudp"][base[c]["v"]] for c in tr]), ytr)
            sc["rf_ipudp"] = dict(zip(va, np.split(m.predict_proba(np.concatenate(
                [base[c]["X"]["ipudp"] for c in va]))[:, 1], np.cumsum([base[c]["n"] for c in va])[:-1])))
            m = s42.rf().fit(np.concatenate([t82.age_X(base[c]["n"])[base[c]["v"]] for c in tr]), ytr)
            sc["age"] = dict(zip(va, np.split(m.predict_proba(np.concatenate(
                [t82.age_X(base[c]["n"]) for c in va]))[:, 1], np.cumsum([base[c]["n"] for c in va])[:-1])))
            fk = {}
            for meth, s in sc.items():
                vs, vv, vo = [s[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
                rows = cv.val_table(vs, vv, vo, H, cv.cands(vs, vv))
                fk[meth] = rows
                for b in t78.BUDGETS:
                    if cv.budget_thr(rows, b) != ref["folds"][k]["thr"][meth][f"fa{b}"]:
                        out["thr_mismatch"] += 1
            out["folds"][k] = fk
        f.write_bytes(pickle.dumps(out))
        print(f"  testbed draw {r} ({time.time() - t0:.0f} s); thresholds differing from Round 8: "
              f"{out['thr_mismatch']}", flush=True)


def t6_stage():
    """CUSUM and GRU refitted with the code of 48_temporal_baselines.run, keeping the validation tables."""
    Z1DIR.mkdir(parents=True, exist_ok=True)
    for app in APPS:
        base, _, cids, cols = s42.load_app(app, "ipudp", F.CACHE)
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        cus = {c: t48.cusum_scores(base[c]["X"], cols) for c in cids}
        for r in F.DRAWS:
            f = Z1DIR / f"t6_{app}_draw{r}.pkl"
            if f.exists():
                continue
            t0 = time.time()
            st = F.load_store(app, "ipudp", r)
            saved = pickle.load(open(t48.OUT / f"{app}_draw{r}.pkl", "rb"))
            out = dict(folds={}, part_mismatch={"cusum": 0, "gru": 0}, checked=0)
            for k, fk in st["folds"].items():
                te, va, tr = fk["te"], fk["va"], fk["tr"]
                Xtr_rows = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                mu, sd = Xtr_rows.mean(0), Xtr_rows.std(0)
                sd[sd == 0] = 1.0
                Wc = {c: t48.windows(base[c]["X"], mu, sd) for c in tr + va + te}
                net, _ = t48.train_gru(np.concatenate([Wc[c][base[c]["v"]] for c in tr]),
                                       np.concatenate([Y[c][base[c]["v"]] for c in tr]),
                                       np.concatenate([Wc[c][base[c]["v"]] for c in va]),
                                       np.concatenate([Y[c][base[c]["v"]] for c in va]), seed=0)
                gsc = {c: t48.predict(net, Wc[c]) for c in va + te}
                rec = {}
                for m, sc in (("cusum", cus), ("gru", gsc)):
                    vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
                    rows = cv.val_table(vs, vv, vo, 1, cv.cands(vs, vv))
                    thr = cv.budget_thr(rows, 10)
                    for c in te:
                        p = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], 1)
                        q = saved["parts"][(m, "fa10")][c]
                        out["checked"] += m == "cusum"
                        if p["alarm_times"] != q["alarm_times"] or p["warned"] != q["warned"]:
                            out["part_mismatch"][m] += 1
                    rec[m] = dict(rows=rows, scores={c: np.asarray(sc[c], np.float32) for c in te})
                out["folds"][k] = dict(te=te, **rec)
            f.write_bytes(pickle.dumps(out))
            print(f"  T6 refit {app} draw {r} ({time.time() - t0:.0f} s); test parts differing from T6: "
                  f"{out['part_mismatch']}", flush=True)


def nowcast_score(est):
    """1 - est(s) / median(est(s-10..s-1)); 0 with fewer than 5 earlier rows."""
    out = np.zeros(len(est))
    for s in range(len(est)):
        ref = est[max(0, s - 10):s]
        if len(ref) >= 5:
            m = np.median(ref)
            out[s] = 1.0 - est[s] / m if m > 0 else 0.0
    return out


def nowcast_stage():
    """Z4: random forest regressor of the present frame rate, alarm on its estimated fall."""
    from sklearn.ensemble import RandomForestRegressor
    Z1DIR.mkdir(parents=True, exist_ok=True)
    for app in APPS:
        base, cids = F.load_base(app)
        for r in F.DRAWS:
            f = Z1DIR / f"nowcast_{app}_draw{r}.pkl"
            if f.exists():
                continue
            t0 = time.time()
            st = F.load_store(app, "ipudp", r)
            out = dict(folds={})
            for k, fk in st["folds"].items():
                tr, va, te = fk["tr"], fk["va"], fk["te"]
                lab = {c: np.isfinite(base[c]["fps"]) for c in tr}
                m = RandomForestRegressor(n_estimators=200, min_samples_leaf=5, n_jobs=-1, random_state=0).fit(
                    np.concatenate([base[c]["X"][lab[c]] for c in tr]),
                    np.concatenate([base[c]["fps"][lab[c]] for c in tr]))
                vt = va + te
                est = dict(zip(vt, np.split(m.predict(np.concatenate([base[c]["X"] for c in vt])),
                                            np.cumsum([base[c]["n"] for c in vt])[:-1])))
                sc = {c: nowcast_score(est[c]) for c in vt}
                vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
                rows = cv.val_table(vs, vv, vo, H, cv.cands(vs, vv))
                out["folds"][k] = dict(te=te, rows=rows, scores={c: sc[c] for c in te},
                                       est={c: est[c].astype(np.float32) for c in te})
            f.write_bytes(pickle.dumps(out))
            print(f"  nowcast {app} draw {r} ({time.time() - t0:.0f} s)", flush=True)


def z4(D):
    rows = []
    for app in APPS:
        name = f"{app}, lab"
        d = D[name]
        ids, base, W = d["ids"], d["base"], d["W"]
        P = {"registered": [], "zero-alarm": []}
        fb = n = 0
        err = []
        for r in F.DRAWS:
            z = pickle.loads((Z1DIR / f"nowcast_{app}_draw{r}.pkl").read_bytes())
            pr, pz = {}, {}
            for fk in z["folds"].values():
                n += 1
                fb += not met(fk["rows"], 10)
                tr_, tz = cv.budget_thr(fk["rows"], 10), zero_thr(fk["rows"], 10)
                for c in fk["te"]:
                    s, on, v = fk["scores"][c], base[c]["on"], base[c]["v"]
                    pr[c] = Q.score_call(Q.alarm_list(s, tr_), on, v, H)
                    pz[c] = Q.score_call(Q.alarm_list(s, tz), on, v, H)
                    ok = np.isfinite(base[c]["fps"])
                    err.append(np.abs(fk["est"][c][ok] - base[c]["fps"][ok]))
            P["registered"].append(pr)
            P["zero-alarm"].append(pz)
        mae = float(np.mean(np.concatenate(err)))
        R = {"rf_ipudp": F.five_draw([d["parts"][r]["rf_ipudp"] for r in F.DRAWS], ids, W),
             "random": F.five_draw([d["parts"][r]["random"] for r in F.DRAWS], ids, W)}
        for rule in ("registered", "zero-alarm"):
            if rule == "zero-alarm" and fb == 0:
                continue
            N = F.five_draw(P[rule], ids, W)
            row = res_row(name, "nowcast", rule, 10, N, R["rf_ipudp"])
            lo, hi = F.ci(N["share_ge3"][2] - R["random"]["share_ge3"][2])
            row.update(minus_random=N["share_ge3"][0] - R["random"]["share_ge3"][0], minus_random_lo=lo,
                       minus_random_hi=hi, fold_draws=n, fell_back=fb, fps_mae=mae)
            rows.append(row)
    return rows


# ------------------------------------------------------------------------------------------------ Z1
def store_audit():
    rows = []
    for app in APPS:
        for s in ("ipudp", "rtp"):
            cnt = {}
            for r in F.DRAWS:
                for fk in F.load_store(app, s, r)["folds"].values():
                    for (m, h), fl in fk["budget_met"].items():
                        for b, ok in fl.items():
                            c = cnt.setdefault((m, h, b), [0, 0])
                            c[0] += 1
                            c[1] += not ok
            for (m, h, b), (n, fb) in sorted(cnt.items()):
                rows.append(dict(dataset=f"{app}, lab", analysis=f"score store ({s})", method=m, h=h, budget=b,
                                 fold_draws=n, fell_back=fb, undetermined=0))
    return rows


def age_audit():
    rows = []
    for app in APPS:
        fl = [fk["met"] for r in F.DRAWS for fk in pickle.loads((t82.Y3DIR / f"{app}_draw{r}.pkl").read_bytes())[
            "folds"].values()]
        for b in s42.BUDGETS:
            rows.append(dict(dataset=f"{app}, lab", analysis="Y3 call age", method="age", h=1, budget=f"fa{b}",
                             fold_draws=len(fl), fell_back=sum(not x[f"fa{b}"] for x in fl), undetermined=0))
    return rows


def main_grid_audit():
    """LR / gradient boosting (and the random forest as a check): a fold-draw provably met fa10 when its fa10 and fa5
    alarms differ on some test call; otherwise undetermined."""
    rows = []
    for app in APPS:
        for tag, s in (("rtpcalls", "ipudp"), ("rtp", "rtp")):
            res = {}
            for r in F.DRAWS:
                st = F.load_store(app, "ipudp", r)
                fold_of = {c: k for k, fk in st["folds"].items() for c in fk["te"]}
                d = pickle.load(open(Path("results/main") / f"cv_in_lab_{app}_shift1_{tag}_draw{r}_parts.pkl", "rb"))
                for (m, h), lst in d["parts"]["fa10"].items():
                    if h != 1 or m == "majority" or m.startswith(("rm_", "vr_")):
                        continue
                    l5 = d["parts"]["fa5"][(m, h)]
                    assert len(lst) == len(d["order"])
                    diff = {}
                    for c, p10, p5 in zip(d["order"], lst, l5):
                        k = fold_of[c]
                        diff[k] = diff.get(k, False) or (list(p10["alarm_times"]) != list(p5["alarm_times"]))
                    acc = res.setdefault(m, [0, 0])
                    acc[0] += len(diff)
                    acc[1] += sum(not v for v in diff.values())
            for m, (n, und) in res.items():
                rows.append(dict(dataset=f"{app}, lab", analysis=f"main grid ({s})", method=m, h=1, budget="fa10",
                                 fold_draws=n, fell_back=np.nan, undetermined=und))
    return rows


def t6_audit():
    rows = []
    for app in APPS:
        for m in ("cusum", "gru"):
            n = fb = mism = 0
            for r in F.DRAWS:
                z = pickle.loads((Z1DIR / f"t6_{app}_draw{r}.pkl").read_bytes())
                mism += z["part_mismatch"][m]
                for fk in z["folds"].values():
                    n += 1
                    fb += not met(fk[m]["rows"], 10)
            rows.append(dict(dataset=f"{app}, lab", analysis="T6 refit", method=m, h=1, budget="fa10", fold_draws=n,
                             fell_back=fb, undetermined=0, refit_parts_differing=mism))
    return rows


def testbed_check(Z):
    """Rebuilt testbed thresholds against the Round 8 ones: largest absolute difference and number of test calls whose
    alarms differ (an exact-equality count alone flags last-bit differences of refitted forests)."""
    rows = []
    for r in F.DRAWS:
        y = pickle.loads((t78.PARTS / f"review_draw{r}.pkl").read_bytes())
        for k, fk in y["folds"].items():
            for m, rows_ in Z[r]["folds"][k].items():
                for b in t78.BUDGETS:
                    t_new, t_old = cv.budget_thr(rows_, b), fk["thr"][m][f"fa{b}"]
                    if t_new == t_old:
                        continue
                    nd = sum(list(Q.alarm_list(fk["scores"][m][c], t_new)) != list(Q.alarm_list(fk["scores"][m][c],
                                                                                                  t_old))
                             for c in fk["te"])
                    rows.append(dict(draw=r, fold=k, method=m, budget=b, abs_diff=abs(t_new - t_old),
                                     test_calls_with_different_alarms=nd))
    T = pd.DataFrame(rows, columns=["draw", "fold", "method", "budget", "abs_diff", "test_calls_with_different_alarms"])
    T.to_csv(F.OUT / "z1_testbed_threshold_check.csv", index=False)
    print("testbed thresholds differing from Round 8:", len(T), "max |diff|", T.abs_diff.max() if len(T) else 0,
          "test calls with different alarms:", int(T.test_calls_with_different_alarms.sum()) if len(T) else 0)
    return T


def testbed_audit():
    rows = []
    Z = [pickle.loads((t78.PARTS / f"z1_testbed_draw{r}.pkl").read_bytes()) for r in F.DRAWS]
    mism = int(testbed_check(Z).test_calls_with_different_alarms.sum())
    for m in ("rf_ipudp", "rule", "random", "age"):
        for b in t78.BUDGETS:
            fl = [met(z["folds"][k][m], b) for z in Z for k in z["folds"]]
            rows.append(dict(dataset="teams, testbed", analysis="X1 step 2 / Y3 rebuild", method=m, h=1,
                             budget=f"fa{b}", fold_draws=len(fl), fell_back=sum(not x for x in fl), undetermined=0,
                             refit_parts_differing=mism))
    return rows, Z


def res_row(name, meth, rule, b, R, ref=None):
    row = dict(dataset=name, method=meth, label=LABEL[meth], threshold_rule=rule, budget=b)
    for k in ("share_ge3", "fa_per_hour", "recall"):
        row[k] = R[k][0]
        row[f"{k}_lo"], row[f"{k}_hi"] = F.ci(R[k][2])
    if ref is not None:
        row["rf_minus"] = ref["share_ge3"][0] - R["share_ge3"][0]
        row["rf_minus_lo"], row["rf_minus_hi"] = F.ci(ref["share_ge3"][2] - R["share_ge3"][2])
    return row


def zero_alarm(D, Ztb):
    """Cells recomputed with the zero-alarm rule (registered values alongside)."""
    out = []
    for app in APPS:
        name = f"{app}, lab"
        d = D[name]
        ids, base, W = d["ids"], d["base"], d["W"]
        rf = F.five_draw([d["parts"][r]["rf_ipudp"] for r in F.DRAWS], ids, W)
        # call age: registered parts from Round 8; zero-alarm = registered threshold where met, else no alarm
        reg, zer = [], []
        for r in F.DRAWS:
            y = pickle.loads((t82.Y3DIR / f"{app}_draw{r}.pkl").read_bytes())
            pz = {}
            for fk in y["folds"].values():
                t = fk["thr"]["fa10"] if fk["met"]["fa10"] else np.inf
                for c in fk["te"]:
                    pz[c] = Q.score_call(Q.alarm_list(fk["scores"][c], t), base[c]["on"], base[c]["v"], H)
            reg.append(d["parts"][r]["age"])
            zer.append(pz)
        out.append(res_row(name, "age", "registered", 10, F.five_draw(reg, ids, W), rf))
        out.append(res_row(name, "age", "zero-alarm", 10, F.five_draw(zer, ids, W), rf))
        for m in ("cusum", "gru"):
            reg, zer = [], []
            for r in F.DRAWS:
                z = pickle.loads((Z1DIR / f"t6_{app}_draw{r}.pkl").read_bytes())
                pr, pz = {}, {}
                for fk in z["folds"].values():
                    tr_, tz = cv.budget_thr(fk[m]["rows"], 10), zero_thr(fk[m]["rows"], 10)
                    for c in fk["te"]:
                        s = fk[m]["scores"][c]
                        pr[c] = Q.score_call(Q.alarm_list(s, tr_), base[c]["on"], base[c]["v"], H)
                        pz[c] = Q.score_call(Q.alarm_list(s, tz), base[c]["on"], base[c]["v"], H)
                reg.append(pr)
                zer.append(pz)
            out.append(res_row(name, m, "registered", 10, F.five_draw(reg, ids, W), rf))
            out.append(res_row(name, m, "zero-alarm", 10, F.five_draw(zer, ids, W), rf))
    # testbed: every method and budget, both rules
    d = D["teams, testbed"]
    ids, base, W = d["ids"], d["base"], d["W"]
    Y = [pickle.loads((t78.PARTS / f"review_draw{r}.pkl").read_bytes()) for r in F.DRAWS]
    for b in t78.BUDGETS:
        R = {}
        for rule in ("registered", "zero-alarm"):
            for m in ("rf_ipudp", "rule", "random", "age"):
                P = []
                for r in F.DRAWS:
                    p = {}
                    for k, fk in Y[r]["folds"].items():
                        rows = Ztb[r]["folds"][k][m]
                        t = fk["thr"][m][f"fa{b}"]                  # Round 8 threshold (= X1 step 2)
                        if rule == "zero-alarm" and not met(rows, b):
                            t = np.inf
                        for c in fk["te"]:
                            p[c] = Q.score_call(Q.alarm_list(fk["scores"][m][c], t), base[c]["on"], base[c]["v"], H)
                    P.append(p)
                R[(rule, m)] = F.five_draw(P, ids, W)
            for m in ("rule", "random", "age"):
                out.append(res_row("teams, testbed", m, rule, b, R[(rule, m)], R[(rule, "rf_ipudp")]))
            out.append(res_row("teams, testbed", "rf_ipudp", rule, b, R[(rule, "rf_ipudp")]))
    return out


# ------------------------------------------------------------------------------------------------ Z2
def avg_parts(lst):
    return {f: float(np.mean([p[f] if f != "false_alarms" else Q.false_alarms(p) for p in lst])) for f in FIELDS}


def swap_parts(folds, base, r, other):
    """folds: list of (te, thr, scores). Returns ({cid: part averaged over N_SWAP donor draws}, dropped cids)."""
    acc, dropped = {}, set()
    for j in range(N_SWAP):
        g = np.random.default_rng([5000 + r, j])
        for te, thr, sc in folds:
            for c in te:
                el = [x for x in te if x != c and other(x, c) and base[x]["n"] >= base[c]["n"]]
                if not el:
                    dropped.add(c)
                    continue
                dnr = el[int(g.integers(len(el)))]
                p = Q.score_call(Q.alarm_list(np.asarray(sc[dnr], float)[:base[c]["n"]], thr), base[c]["on"],
                                 base[c]["v"], H)
                acc.setdefault(c, []).append(p)
    return {c: avg_parts(v) for c, v in acc.items()}, dropped


def z2(D):
    rows = []
    for name, d in D.items():
        base = d["base"]
        S, drop = [], set()
        for r in F.DRAWS:
            if name.endswith("lab"):
                st = F.load_store(name.split(",")[0], "ipudp", r)
                folds = [(fk["te"], fk["thr"][("random_forest", H)]["fa10"], fk["scores"][("random_forest", H)])
                         for fk in st["folds"].values()]
                other = lambda x, c: base[x]["key"] != base[c]["key"]
            else:
                y = pickle.loads((t78.PARTS / f"review_draw{r}.pkl").read_bytes())
                folds = [(fk["te"], fk["thr"]["rf_ipudp"]["fa10"], fk["scores"]["rf_ipudp"])
                         for fk in y["folds"].values()]
                other = lambda x, c: t78.block(x) != t78.block(c)
            p, dr = swap_parts(folds, base, r, other)
            S.append(p)
            drop |= dr
        ids = [c for c in d["ids"] if c not in drop]
        W = F.weights(len(ids)) if name.endswith("lab") else cv.boot_weights([t78.block(c) for c in ids], F.B)
        R = {"swapped": F.five_draw(S, ids, W)}
        for m in ("rf_ipudp", "random"):
            R[m] = F.five_draw([d["parts"][r][m] for r in F.DRAWS], ids, W)
        for m in ("rf_ipudp", "swapped", "random"):
            row = dict(dataset=name, method=m, calls=len(ids), dropped=len(drop))
            for k in ("share_ge3", "fa_per_hour", "recall"):
                row[k] = R[m][k][0]
                row[f"{k}_lo"], row[f"{k}_hi"] = F.ci(R[m][k][2])
            rows.append(row)
        for a, b in (("rf_ipudp", "swapped"), ("swapped", "random")):
            lo, hi = F.ci(R[a]["share_ge3"][2] - R[b]["share_ge3"][2])
            rows.append(dict(dataset=name, method=f"{a} - {b}", calls=len(ids), dropped=len(drop),
                             share_ge3=R[a]["share_ge3"][0] - R[b]["share_ge3"][0], share_ge3_lo=lo, share_ge3_hi=hi))
        print(f"  Z2 {name} done", flush=True)
    return rows


# ------------------------------------------------------------------------------------------------ Z3
def num(c):
    return int(c.split("/")[1].split(".")[0])


def z3():
    D, ids = t78.load()
    P = [pickle.loads((t78.PARTS / f"primary_draw{r}.pkl").read_bytes()) for r in F.DRAWS]
    keys = {"rf_ipudp": ("ipudp", "random forest", 1, "fa10"), "rule": ("ipudp", "byte-rate rule", 1, "fa10"),
            "random": ("ipudp", "random alarms", 1, "fa10")}
    X = pd.read_csv(F.OUT / "x1_testbed" / "x1_step2.csv")
    ref = X[(X.condition == "primary") & (X.rule == "fa10") & X.group.str.startswith("all") & (X.setting == "ipudp")
            & (X.method == "random forest") & (X.h == 1)].iloc[0]
    rows = []
    for unit in (50, 100, 200, "call"):
        W = F._weights(len(ids), F.B) if unit == "call" else cv.boot_weights([num(c) // unit for c in ids], F.B)
        R = {m: F.five_draw([p[k] for p in P], ids, W) for m, k in keys.items()}
        lab = "calls" if unit == "call" else f"blocks of {unit}"
        nblk = len(ids) if unit == "call" else len({num(c) // unit for c in ids})
        for m in keys:
            for k in ("share_ge3", "fa_per_hour"):
                lo, hi = F.ci(R[m][k][2])
                rows.append(dict(unit=lab, resampled_units=nblk, quantity=f"{k} {m}", estimate=R[m][k][0], lo=lo,
                                 hi=hi))
        for b in ("random", "rule"):
            lo, hi = F.ci(R["rf_ipudp"]["share_ge3"][2] - R[b]["share_ge3"][2])
            rows.append(dict(unit=lab, resampled_units=nblk, quantity=f"share_ge3 rf_ipudp - {b}",
                             estimate=R["rf_ipudp"]["share_ge3"][0] - R[b]["share_ge3"][0], lo=lo, hi=hi))
        if unit == 100:                                            # must reproduce x1_step2.csv
            lo, hi = F.ci(R["rf_ipudp"]["share_ge3"][2])
            assert np.isclose(lo, ref.share_ge3_lo) and np.isclose(hi, ref.share_ge3_hi), (lo, hi, ref.share_ge3_lo)
            lo, hi = F.ci(R["rf_ipudp"]["share_ge3"][2] - R["random"]["share_ge3"][2])
            assert np.isclose(lo, ref.share_ge3_minus_random_lo) and np.isclose(hi, ref.share_ge3_minus_random_hi)
    return rows


# ------------------------------------------------------------------------------------------------ summary
def summary():
    t0 = time.time()
    D = t82.datasets()
    tb_rows, Ztb = testbed_audit()
    audit = store_audit() + age_audit() + t6_audit() + main_grid_audit() + tb_rows
    for a in ("S1 receiver statistics", "U1 visibility", "U4 shift", "R3/W1/W2 transfer", "V1 relative features",
              "R4 history length"):
        audit.append(dict(dataset="lab", analysis=a, method="random forest", h=1, budget="fa10", fold_draws=np.nan,
                          fell_back=np.nan, undetermined=np.nan, note="not audited: budget flags not stored"))
    pd.DataFrame(audit).to_csv(F.OUT / "z1_fallback_audit.csv", index=False)
    pd.DataFrame(zero_alarm(D, Ztb)).to_csv(F.OUT / "z1_zero_alarm.csv", index=False)
    pd.DataFrame(z2(D)).to_csv(F.OUT / "z2_swap.csv", index=False)
    pd.DataFrame(z3()).to_csv(F.OUT / "z3_block_size.csv", index=False)
    pd.DataFrame(z4(D)).to_csv(F.OUT / "z4_nowcast.csv", index=False)
    ages = []                                                      # descriptive: where onsets fall in a call
    for name, d in D.items():
        on = np.concatenate([np.asarray(d["base"][c]["on"], int) for c in d["ids"]])
        n = np.array([d["base"][c]["n"] for c in d["ids"]])
        ages.append(dict(dataset=name, onsets=len(on), first_s=int(on.min()), last_s=int(on.max()),
                         median_s=float(np.median(on)), median_call_s=float(np.median(n))))
    pd.DataFrame(ages).to_csv(F.OUT / "z_onset_ages.csv", index=False)
    F.write_meta(F.OUT / "z_review2_meta.json", "Round 9 (Z1-Z3, post hoc)", t0, dict(
        h=H, budget="fa10 (testbed also fa5, fa20)", zero_alarm="registered rule plus a candidate above every score",
        swap=dict(draws=N_SWAP, seeds="default_rng([5000 + r, j])",
                  donor="same test fold, different profile (lab) / block of 100 (testbed), at least as long"),
        block_sizes=[50, 100, 200, "call"]))
    pd.set_option("display.width", 250)
    for f in ("z1_fallback_audit", "z1_zero_alarm", "z2_swap", "z3_block_size", "z4_nowcast"):
        print(f"--- {f}")
        T = pd.read_csv(F.OUT / f"{f}.csv")
        if f == "z1_fallback_audit":
            T = T[(T.fell_back.fillna(1) > 0) | (T.undetermined.fillna(1) > 0)]
        print(T.round(4).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--testbed", action="store_true")
    ap.add_argument("--t6", action="store_true")
    ap.add_argument("--nowcast", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.nowcast:
        nowcast_stage()
    if a.t6:
        t6_stage()
    if a.testbed:
        testbed_stage()
    if a.summary:
        summary()
