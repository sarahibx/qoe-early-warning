"""Round 8 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (post hoc, prompted by an external review of the paper draft).

Y1  comparison at matched realised false-alarm rates (retrospective): per draw and method, one threshold over the pooled
    test scores; share_at(b) = largest share of onsets warned >= 3 s with pooled test FA/h <= b, b in {2, 5, 10},
    recomputed inside every bootstrap resample. Oracle operating points (test labels), not deployable.
Y2  alarm accounting at the primary point (fa10): alarms, unmatched alarms and alarms during degradation per monitored
    hour; false alarms per unmasked hour (as reported); three precisions; false alarms in the last WMAX + 1 s of a call.
Y3  call-age baseline: the random forest (main settings) on one input, the elapsed seconds s since the call's first
    labelled second; same rows, targets, folds, fa10 rule and scoring as the primary model.

Random forest IP/UDP, h = 1. vcaml Meet and Teams from the score store (42_score_store.py); the testbed (MMSys 2024,
X1 step 2) scores are rebuilt with the code of 78_testbed_warning.py and checked against its saved parts. Five-draw
means; vcaml intervals from the profile-level bootstrap, testbed intervals from the block bootstrap (B = 2000, seed
12345), paired across methods.

Usage (from v2/):
  python 82_review_analyses.py --testbed    # rebuild testbed scores + call-age models there (about 25 min)
  python 82_review_analyses.py --vcaml      # call-age models on vcaml
  python 82_review_analyses.py --summary
Outputs: results/final/y1_matched_rate.csv, y1_matched_rate_diffs.csv, y2_alarm_accounting.csv, y3_call_age.csv
(+ y_review_meta.json); call-age scores in results/final/y3/; testbed scores in <cache>_x1s2/review_draw<r>.pkl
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

_spec = importlib.util.spec_from_file_location("t78", Path(__file__).with_name("78_testbed_warning.py"))
t78 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t78)
s42, cv = F.s42, F.cv

H = 1
APPS = ("meet", "teams")
BS = (2, 5, 10)
LEVELS = 1.0 - 10.0 ** (-np.round(np.arange(0.5, 5.5001, 0.02), 2))
Y3DIR = F.OUT / "y3"
VC_METHODS = {"rf_ipudp": ("ipudp", "random_forest"), "rf_rtp": ("rtp", "random_forest"),
              "rule": ("ipudp", "traffic_change"), "random": ("ipudp", "random")}
TB_METHODS = {"rf_ipudp": "random forest", "rule": "byte-rate rule", "random": "random alarms"}
LABEL = {"rf_ipudp": "random forest, IP/UDP", "rf_rtp": "random forest, IP/UDP + RTP", "rule": "byte-rate rule",
         "random": "random alarms", "age": "call age only"}


def age_X(n):
    return np.arange(n, dtype=float)[:, None]


# ------------------------------------------------------------------------------------------------ call-age models
def vcaml_stage():
    Y3DIR.mkdir(parents=True, exist_ok=True)
    for app in APPS:
        base, cids = F.load_base(app)
        for r in F.DRAWS:
            f = Y3DIR / f"{app}_draw{r}.pkl"
            if f.exists():
                continue
            t0 = time.time()
            st = F.load_store(app, "ipudp", r)
            out = dict(app=app, draw=r, folds={})
            for k, fk in st["folds"].items():
                tr, va, te = fk["tr"], fk["va"], fk["te"]
                ytr = np.concatenate([Q.make_targets(base[c]["n"], base[c]["on"], H, Q.LEAD_MAX_S)[base[c]["v"]]
                                      for c in tr])
                m = s42.rf().fit(np.concatenate([age_X(base[c]["n"])[base[c]["v"]] for c in tr]), ytr)
                vt = va + te
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([age_X(base[c]["n"]) for c in vt]))[:, 1],
                                           cuts)))
                thr, met = s42.thresholds(sc, base, va, H)
                out["folds"][k] = dict(te=te, va=va, thr=thr, met=met, scores={c: sc[c] for c in te})
            f.write_bytes(pickle.dumps(out))
            print(f"  call age, {app} draw {r} ({time.time() - t0:.0f} s)", flush=True)


def testbed_base():
    D, ids = t78.load()
    return t78.build(D, ids, t78.primary_shift(), 0.5), ids


def testbed_stage():
    base, ids = testbed_base()
    ge = {}
    for c in ids:
        ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
    for r in F.DRAWS:
        f = t78.PARTS / f"review_draw{r}.pkl"
        if f.exists():
            continue
        t0 = time.time()
        saved = pickle.loads((t78.PARTS / f"primary_draw{r}.pkl").read_bytes())
        rng = np.random.default_rng(2000 + r)                       # the stream of 78_testbed_warning.run_cond
        folds = cv.make_folds(ge, rng, cv.K)
        k_of = {g: i for i, fo in enumerate(folds) for g in fo}
        fold_of = {c: k_of[base[c]["key"]] for c in ids}
        rsc = {c: rng.random(base[c]["n"]) for c in ids}
        tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in ids}
        out = dict(draw=r, fold_of=fold_of, folds={}, mismatch={m: 0 for m in TB_METHODS}, checked=0)
        for k in range(cv.K):
            te = [c for c in ids if fold_of[c] == k]
            va = [c for c in ids if fold_of[c] == (k + 1) % cv.K]
            tr = [c for c in ids if fold_of[c] not in (k, (k + 1) % cv.K)]
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            ytr = np.concatenate([Q.make_targets(base[c]["n"], base[c]["on"], H, Q.LEAD_MAX_S)[base[c]["v"]]
                                  for c in tr])
            sc = {}
            m = s42.rf().fit(np.concatenate([base[c]["X"]["ipudp"][base[c]["v"]] for c in tr]), ytr)
            sc["rf_ipudp"] = dict(zip(vt, np.split(m.predict_proba(
                np.concatenate([base[c]["X"]["ipudp"] for c in vt]))[:, 1], cuts)))
            m = s42.rf().fit(np.concatenate([age_X(base[c]["n"])[base[c]["v"]] for c in tr]), ytr)
            sc["age"] = dict(zip(vt, np.split(m.predict_proba(np.concatenate([age_X(base[c]["n"]) for c in vt]))[:, 1],
                                              cuts)))
            sc["random"], sc["rule"] = rsc, tcs
            fk = dict(te=te, thr={}, scores={})
            for meth, s in sc.items():
                thr = t78.thresholds(s, base, va, H)
                fk["thr"][meth] = thr
                fk["scores"][meth] = {c: np.asarray(s[c], float) for c in te}
                if meth in TB_METHODS:                                  # check against the saved X1 step 2 parts
                    ref = saved[("ipudp", TB_METHODS[meth], H, "fa10")]
                    for c in te:
                        p = Q.score_call(Q.alarm_list(s[c], thr["fa10"]), base[c]["on"], base[c]["v"], H)
                        out["checked"] += 1
                        if (p["alarm_times"] != ref[c]["alarm_times"] or p["warned"] != ref[c]["warned"]
                                or p["false_alarms"] != ref[c]["false_alarms"]):
                            out["mismatch"][meth] += 1
            out["folds"][k] = fk
        f.write_bytes(pickle.dumps(out))
        print(f"  testbed draw {r} ({time.time() - t0:.0f} s); parts differing from X1 step 2: {out['mismatch']}",
              flush=True)


# ------------------------------------------------------------------------------------------------ data per dataset
def datasets(testbed=True):
    """name -> dict(base, ids, W, startup, scores[draw][meth] = {cid: test scores}, thr[draw][meth] = {cid: fa10 thr},
    parts[draw][meth] = {cid: fa10 part})."""
    out = {}
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        S, T, P = [], [], []
        for r in F.DRAWS:
            stores = {s: F.load_store(app, s, r) for s in ("ipudp", "rtp")}
            sd, td, pd_ = {}, {}, {}
            for key, (s, m) in VC_METHODS.items():
                sd[key], td[key] = {}, {}
                for fk in stores[s]["folds"].values():
                    for c in fk["te"]:
                        sd[key][c] = np.asarray(fk["scores"][(m, H)][c], float)
                        td[key][c] = fk["thr"][(m, H)]["fa10"]
                pd_[key] = F.parts_for(stores[s], base, m, H, "fa10")
            y = pickle.loads((Y3DIR / f"{app}_draw{r}.pkl").read_bytes())
            sd["age"], td["age"], pd_["age"] = {}, {}, {}
            for fk in y["folds"].values():
                for c in fk["te"]:
                    sd["age"][c], td["age"][c] = fk["scores"][c], fk["thr"]["fa10"]
                    pd_["age"][c] = Q.score_call(Q.alarm_list(fk["scores"][c], fk["thr"]["fa10"]), base[c]["on"],
                                                 base[c]["v"], H)
            S.append(sd), T.append(td), P.append(pd_)
        out[f"{app}, lab"] = dict(base=base, ids=ids, W=F.weights(len(ids)), startup=Q.PRIMARY.startup, scores=S,
                                  thr=T, parts=P, methods=list(VC_METHODS) + ["age"])
    if not testbed:
        return out
    base, ids = testbed_base()
    ids = sorted(ids)
    S, T, P, mism = [], [], [], {}
    for r in F.DRAWS:
        y = pickle.loads((t78.PARTS / f"review_draw{r}.pkl").read_bytes())
        mism[r] = y["mismatch"]
        sd, td, pd_ = {}, {}, {}
        for fk in y["folds"].values():
            for meth, sc in fk["scores"].items():
                for c in fk["te"]:
                    sd.setdefault(meth, {})[c] = sc[c]
                    td.setdefault(meth, {})[c] = fk["thr"][meth]["fa10"]
                    pd_.setdefault(meth, {})[c] = Q.score_call(Q.alarm_list(sc[c], fk["thr"][meth]["fa10"]),
                                                               base[c]["on"], base[c]["v"], H)
        S.append(sd), T.append(td), P.append(pd_)
    out["teams, testbed"] = dict(base=base, ids=ids, W=cv.boot_weights([t78.block(c) for c in ids], F.B),
                                 startup=t78.STARTUP, scores=S, thr=T, parts=P, methods=list(TB_METHODS) + ["age"],
                                 mismatch=mism)
    return out


def ci(x):
    return F.ci(x)


# ------------------------------------------------------------------------------------------------ Y1
def y1(name, d):
    ids, base, W = d["ids"], d["base"], d["W"]
    ev = np.array([len(base[c]["on"]) for c in ids], float)
    hr = np.array([base[c]["v"].sum() / 3600.0 for c in ids], float)
    EV, HR = W @ ev, W @ hr
    res = {}
    for meth in d["methods"]:
        pts, fas, bss = [], [], []
        for r in F.DRAWS:
            sc = d["scores"][r][meth]
            pooled = np.concatenate([sc[c][d["startup"]:] for c in ids])
            cand = np.append(np.unique(np.quantile(pooled, LEVELS)), np.inf)
            D3 = np.zeros((len(ids), len(cand)))
            FP = np.zeros((len(ids), len(cand)))
            for i, c in enumerate(ids):
                smax = sc[c][d["startup"]:].max() if len(sc[c]) > d["startup"] else -np.inf
                for j, thr in enumerate(cand):
                    if thr > smax:
                        break
                    p = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], H)
                    D3[i, j], FP[i, j] = p["warned_dw3"], Q.false_alarms(p)
            sh, fa = D3.sum(0) / ev.sum(), FP.sum(0) / hr.sum()
            pt, fr = {}, {}
            for b in BS:
                ok = fa <= b
                j = int(np.argmax(np.where(ok, sh, -1)))
                pt[b], fr[b] = sh[j], fa[j]
            pts.append(pt), fas.append(fr)
            bsh, bfa = (W @ D3) / EV[:, None], (W @ FP) / HR[:, None]
            bss.append({b: np.where(bfa <= b, bsh, -1).max(1) for b in BS})
        res[meth] = {b: (float(np.mean([p[b] for p in pts])), np.array([p[b] for p in pts]),
                         np.mean(np.stack([x[b] for x in bss]), 0), float(np.mean([f[b] for f in fas])))
                     for b in BS}
        print(f"  Y1 {name} {meth} done", flush=True)
    rows, drows = [], []
    for meth, R in res.items():
        for b in BS:
            pt, per, arr, fa = R[b]
            lo, hi = ci(arr)
            rows.append(dict(dataset=name, method=meth, label=LABEL[meth], b=b, share_at=pt, share_at_lo=lo,
                             share_at_hi=hi, share_at_min=per.min(), share_at_max=per.max(), fa_per_hour_reached=fa))
    comps = [("rf_ipudp", "random"), ("rf_ipudp", "rule"), ("rf_ipudp", "age")]
    if "rf_rtp" in res:
        comps.append(("rf_rtp", "rf_ipudp"))
    for a, c in comps:
        for b in BS:
            lo, hi = ci(res[a][b][2] - res[c][b][2])
            drows.append(dict(dataset=name, comparison=f"{a} - {c}", b=b, diff=res[a][b][0] - res[c][b][0],
                              diff_lo=lo, diff_hi=hi))
    return rows, drows


# ------------------------------------------------------------------------------------------------ Y2
def call_counts(p, n, v):
    matched = {t - lead for t, lead in zip(p["onsets"], p["onset_leads"]) if lead is not None}
    false = [s for s in p["alarm_times"] if s not in matched and v[s]]
    assert len(false) == p["false_alarms"]
    end0 = n - (Q.WMAX + 1)
    return dict(al=p["alarms"], tp=p["warned"], d3=p["warned_dw3"], deg=p["deg_alarms"], fp=p["false_alarms"],
                un=p["alarms"] - p["warned"], hr=p["hours"], hra=p["hours_all"],
                fpe=sum(1 for s in false if s >= end0), hre=float(v[max(end0, 0):].sum()) / 3600.0)


def y2_metrics(T):
    with np.errstate(all="ignore"):
        return dict(alarms_per_h=T["al"] / T["hra"], unmatched_per_h=T["un"] / T["hra"],
                    degraded_alarms_per_h=T["deg"] / T["hra"], fa_per_h=T["fp"] / T["hr"],
                    precision_reported=T["tp"] / (T["tp"] + T["fp"]), precision_any_credit=T["tp"] / T["al"],
                    precision_ge3=T["d3"] / T["al"], fa_share_last11=T["fpe"] / T["fp"],
                    time_share_last11=T["hre"] / T["hr"], fa_per_h_without_last11=(T["fp"] - T["fpe"]) / (T["hr"] - T["hre"]))


def y2(name, d):
    ids, base, W = d["ids"], d["base"], d["W"]
    rows = []
    for meth in d["methods"]:
        pts, bss = [], []
        for r in F.DRAWS:
            C = [call_counts(d["parts"][r][meth][c], base[c]["n"], base[c]["v"]) for c in ids]
            A = {k: np.array([x[k] for x in C], float) for k in C[0]}
            pts.append({k: float(v) for k, v in y2_metrics({k: a.sum() for k, a in A.items()}).items()})
            bss.append(y2_metrics({k: W @ a for k, a in A.items()}))
        row = dict(dataset=name, method=meth, label=LABEL[meth])
        for k in pts[0]:
            row[k] = float(np.nanmean([p[k] for p in pts]))
            row[f"{k}_lo"], row[f"{k}_hi"] = ci(np.nanmean(np.stack([b[k] for b in bss]), 0))
        rows.append(row)
    return rows


# ------------------------------------------------------------------------------------------------ Y3
def y3(name, d):
    ids, W = d["ids"], d["W"]
    R = {m: F.five_draw([d["parts"][r][m] for r in F.DRAWS], ids, W) for m in ("rf_ipudp", "random", "age")}
    rows = []
    for m, res in R.items():
        row = dict(dataset=name, method=m, label=LABEL[m])
        for k in ("share_ge3", "fa_per_hour", "recall"):
            row[k] = res[k][0]
            row[f"{k}_lo"], row[f"{k}_hi"] = ci(res[k][2])
        rows.append(row)
    for a, c in (("rf_ipudp", "age"), ("age", "random")):
        lo, hi = ci(R[a]["share_ge3"][2] - R[c]["share_ge3"][2])
        rows.append(dict(dataset=name, method=f"{a} - {c}", label="difference",
                         share_ge3=R[a]["share_ge3"][0] - R[c]["share_ge3"][0], share_ge3_lo=lo, share_ge3_hi=hi))
    # Added after the Y3 result was seen (post hoc): no call-age threshold meets the budget, because every call has the
    # same score at the same age. Keeping each call's alarms with probability pi = min(1, b / FA/h) thins the policy to
    # b in expectation; its expected warned share is then exactly pi x share (whole calls are kept or dropped).
    one = np.ones((1, len(ids)))
    for b in (10,):
        pts, bss = [], []
        for r in F.DRAWS:
            S = F.sums(d["parts"][r]["age"], ids)
            for Wx, acc in ((one, pts), (W, bss)):
                M = F.metrics(S, Wx)
                acc.append(M["share_ge3"] * np.minimum(1.0, b / M["fa_per_hour"]))
        th = np.nanmean(np.stack(bss), 0)
        lo, hi = ci(th)
        rows.append(dict(dataset=name, method=f"age thinned to {b} FA/h", label="call age, calls kept at random",
                         share_ge3=float(np.mean([p[0] for p in pts])), share_ge3_lo=lo, share_ge3_hi=hi,
                         fa_per_hour=float(b)))
        lo, hi = ci(R["rf_ipudp"]["share_ge3"][2] - th)
        rows.append(dict(dataset=name, method=f"rf_ipudp - age thinned to {b} FA/h", label="difference",
                         share_ge3=R["rf_ipudp"]["share_ge3"][0] - float(np.mean([p[0] for p in pts])),
                         share_ge3_lo=lo, share_ge3_hi=hi))
    return rows


def age_budget():
    """Added after the Y3 result (post hoc): in how many lab fold-draws a validation threshold of the call-age model met
    10 FA/h (otherwise the rule falls back to its highest candidate)."""
    rows = []
    for app in APPS:
        met = [fk["met"]["fa10"] for r in F.DRAWS
               for fk in pickle.loads((Y3DIR / f"{app}_draw{r}.pkl").read_bytes())["folds"].values()]
        rows.append(dict(dataset=f"{app}, lab", fold_draws=len(met), budget_met_on_validation=int(sum(met))))
    pd.DataFrame(rows).to_csv(F.OUT / "y3_call_age_budget.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


def summary():
    t0 = time.time()
    D = datasets()
    mism = D["teams, testbed"]["mismatch"]
    print("testbed parts differing from X1 step 2 (per draw):", mism, flush=True)
    r1, d1, r2, r3 = [], [], [], []
    for name, d in D.items():
        if name == "teams, testbed" and any(v for m in mism.values() for v in m.values()):
            print("  testbed scores do not reproduce X1 step 2: testbed part not reported (protocol rule)")
            continue
        a, b = y1(name, d)
        r1 += a
        d1 += b
        r2 += y2(name, d)
        r3 += y3(name, d)
    pd.DataFrame(r1).to_csv(F.OUT / "y1_matched_rate.csv", index=False)
    pd.DataFrame(d1).to_csv(F.OUT / "y1_matched_rate_diffs.csv", index=False)
    pd.DataFrame(r2).to_csv(F.OUT / "y2_alarm_accounting.csv", index=False)
    pd.DataFrame(r3).to_csv(F.OUT / "y3_call_age.csv", index=False)
    F.write_meta(F.OUT / "y_review_meta.json", "Round 8 (Y1-Y3, post hoc)", t0, dict(
        h=H, budgets_matched=list(BS), quantile_levels="1 - 10^-x, x = 0.5, 0.52, ..., 5.5, plus +inf",
        testbed_bootstrap=f"blocks of 100 call numbers, B = {F.B}, seed {cv.BOOT_SEED}",
        testbed_check={str(k): v for k, v in mism.items()}, end_window_s=Q.WMAX + 1))
    pd.set_option("display.width", 250)
    for f in ("y1_matched_rate", "y1_matched_rate_diffs", "y2_alarm_accounting", "y3_call_age"):
        print(f"--- {f}")
        print(pd.read_csv(F.OUT / f"{f}.csv").round(4).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--testbed", action="store_true")
    ap.add_argument("--vcaml", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--age-budget", action="store_true", help="lab fold-draws where call age met 10 FA/h (post hoc)")
    a = ap.parse_args()
    if a.vcaml:
        vcaml_stage()
    if a.age_budget:
        age_budget()
    if a.testbed:
        testbed_stage()
    if a.summary:
        summary()
