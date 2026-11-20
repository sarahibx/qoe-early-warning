"""V1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: features relative to the call's own last 10 seconds.

r_s = (x_s - m_s) / (|x_s| + |m_s| + 1e-12) for each of the 32 IP/UDP features, m_s = median of the same feature over
rows s-10..s-1 of the call (0 if none). V1 = the 32 relative features; secondary V1 + absolute (64). Random forest
(fixed settings), h = 1. Settings: (a) in-application (score-store folds), (b) cross-application (R3 folds; source fa10
and rate-matched thresholds), (c) throughput hold-out (U4 split; source fa10 and rate matching on the held-out
tertile's other calls), (d) real-world captures (25 fold models, alarms per hour). Overlap diagnostic: domain AUC for
IP/UDP and V1 on the same rows.

Usage (from v2/): python 76_relative_features.py --setting inapp|cross|u4|realworld
Outputs: results/final/v1_<setting>.csv, v1_<setting>_auc.csv (+ meta)
"""
import argparse
import importlib.util
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import final_common as F
import qoe_common as Q

s42, cv = F.s42, F.cv
FSETS = ("V1", "V1 + absolute")


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


w2 = _load("w2", "74_unlabelled_adaptation.py")
r3, u4, t34 = w2.r3, w2.u4, w2.t34


def relative(X):
    """Symmetric relative change of every feature against the median of the call's previous 10 rows."""
    X = np.asarray(X, float)
    M = np.zeros_like(X)
    for s in range(1, len(X)):
        M[s] = np.median(X[max(0, s - 10):s], axis=0)
    R = (X - M) / (np.abs(X) + np.abs(M) + 1e-12)
    R[0] = 0.0
    return R


def feature_views(Xd):
    """call -> {"IP/UDP": X, "V1": R, "V1 + absolute": [R, X]}."""
    out = {}
    for c, X in Xd.items():
        R = relative(X)
        out[c] = {"IP/UDP": X, "V1": R, "V1 + absolute": np.hstack([R, X])}
    return out


def fit_score(V, fs, tr, vt, base, Y):
    m = s42.rf().fit(np.concatenate([V[c][fs][base[c]["v"]] for c in tr]),
                     np.concatenate([Y[c][base[c]["v"]] for c in tr]))
    cuts = np.cumsum([len(V[c][fs]) for c in vt])[:-1]
    return dict(zip(vt, np.split(m.predict_proba(np.concatenate([V[c][fs] for c in vt]))[:, 1], cuts))), m


def auc_rows(V, base, src, tgt_rows, tag):
    """Domain AUC for IP/UDP and V1: source training rows (valid) against target monitored rows."""
    out = dict(tag)
    for fs in ("IP/UDP", "V1"):
        Xs = np.concatenate([V[c][fs][base[c]["v"]] for c in src])
        gs = np.concatenate([[c] * int(base[c]["v"].sum()) for c in src])
        Xt = np.concatenate([x[fs] for _, x in tgt_rows])
        gt = np.concatenate([[c] * len(x[fs]) for c, x in tgt_rows])
        out[f"auc_{fs}"] = w2.domain_diag(Xs, gs, Xt, gt)
    return out


def summarise(conds, ids, refs, extra):
    """conds: name -> list over draws of cid -> part; refs: name -> tag; paired differences."""
    W = F.weights(len(ids))
    R = {k: F.five_draw(v, ids, W) for k, v in conds.items()}
    rows = []
    for k in conds:
        row = dict(extra, condition=k)
        for m in ("share_ge3", "fa_per_hour", "recall"):
            lo, hi = F.ci(R[k][m][2])
            row.update({m: R[k][m][0], f"{m}_lo": lo, f"{m}_hi": hi})
        for ref, tag in refs.items():
            if ref == k or ref not in R:
                continue
            for m in ("share_ge3", "fa_per_hour"):
                lo, hi = F.ci(R[k][m][2] - R[ref][m][2])
                row.update({f"{m}_minus_{tag}": R[k][m][0] - R[ref][m][0], f"{m}_minus_{tag}_lo": lo,
                            f"{m}_minus_{tag}_hi": hi})
        rows.append(row)
    return rows


# ------------------------------------------------------------------------------------------------ (a)
def run_inapp(t0):
    out = []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        V = feature_views({c: base[c]["X"] for c in cids})
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        conds = {"IP/UDP": [], **{fs: [] for fs in FSETS}}
        for r in F.DRAWS:
            st = F.load_store(app, draw=r)
            conds["IP/UDP"].append(F.parts_for(st, base, "random_forest", 1, "fa10"))
            P = {fs: {} for fs in FSETS}
            for k, fk in st["folds"].items():
                for fs in FSETS:
                    sc, _ = fit_score(V, fs, fk["tr"], fk["va"] + fk["te"], base, Y)
                    t = s42.thresholds(sc, base, fk["va"], 1)[0]["fa10"]
                    P[fs].update(w2.parts_at(sc, base, fk["te"], t))
            for fs in FSETS:
                conds[fs].append(P[fs])
            print(f"  inapp {app} draw {r} ({time.time() - t0:.0f} s)", flush=True)
        out += summarise(conds, sorted(cids), {"IP/UDP": "ipudp"}, dict(setting="in-application", app=app,
                                                                      threshold="fa10 (validation)"))
    return out, []


# ------------------------------------------------------------------------------------------------ (b)
def run_cross(t0):
    base = t34.build("../manifest.csv", F.CACHE)
    V = feature_views({c: d["X"] for c, d in base.items()})
    Y = {c: Q.make_targets(d["n"], d["on"], 1, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in t34.APPS}
    TR = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in F.DRAWS]
    R3 = [pickle.load(open(F.OUT / "r3" / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    out, aucs = [], []
    for T in t34.APPS:
        S = "teams" if T == "meet" else "meet"
        P = {(fs, rule): [] for fs in FSETS for rule in ("source fa10", "rate-matched")}
        for r in F.DRAWS:
            D = {k: {} for k in P}
            fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + r, balance_ids=ids[T])
            for k in range(cv.K):
                te = [c for c in ids[T] if fold_of[c] == k]
                pool = [c for c in ids[T] if fold_of[c] != k]
                tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
                va = [c for c in ids[S] if fold_of[c] == (k + 1) % cv.K]
                for fs in FSETS:
                    sc, _ = fit_score(V, fs, tr, va + te + pool, base, Y)
                    t_src = H.fold_thresholds(sc, base, va, 1, rules=("fa10",))["fa10"]
                    rate = r3.rate(sc, va, t_src, r3.mon_hours(base, va))
                    D[(fs, "source fa10")].update(w2.parts_at(sc, base, te, t_src))
                    D[(fs, "rate-matched")].update(w2.parts_at(sc, base, te,
                                                               r3.rate_matched_threshold(sc, base, pool, rate)))
                aucs.append(auc_rows(V, base, tr, [(c, {f: x[Q.monitored(base[c]["n"])] for f, x in V[c].items()})
                                                   for c in pool], dict(setting="cross", target=T, draw=r, fold=k)))
            for key in P:
                P[key].append(D[key])
            print(f"  cross {T} draw {r} ({time.time() - t0:.0f} s)", flush=True)
        order = TR[0][(T, "order")]
        ind = [t[(T, "parts")][("in-app", "fa10")] for t in TR]
        for rule, ref in (("source fa10", [t[(T, "parts")][("transfer", "fa10")] for t in TR]),
                          ("rate-matched", [d[T]["parts"][("label-free (matched)", "all", 0)] for d in R3])):
            conds = {"IP/UDP": ref, **{fs: P[(fs, rule)] for fs in FSETS},
                     "in-domain training (IP/UDP, labelled fa10)": ind}
            out += summarise(conds, order, {"IP/UDP": "ipudp", "in-domain training (IP/UDP, labelled fa10)": "indomain"},
                             dict(setting="cross-application", app=T, threshold=rule))
    return out, aucs


# ------------------------------------------------------------------------------------------------ (c)
def run_u4(t0):
    out, aucs = [], []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        V = feature_views({c: base[c]["X"] for c in cids})
        tert, _ = u4.tertiles(cids)
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        stores = [F.load_store(app, draw=r) for r in F.DRAWS]
        U4 = [pickle.load(open(F.OUT / "u4" / f"draw{r}.pkl", "rb"))[app] for r in F.DRAWS]
        for j in u4.TERT:
            te_all = sorted(c for c in cids if tert[c] == j)
            P = {(fs, rule): [] for fs in ("IP/UDP",) + FSETS for rule in ("source fa10", "rate-matched")}
            P_in = []
            for r in F.DRAWS:
                D = {k: {} for k in P}
                pool = [c for c in cids if tert[c] != j]
                ge = {}
                for c in pool:
                    ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
                folds = cv.make_folds(ge, np.random.default_rng(2000 + r), cv.K)
                k_of = {g: i for i, f in enumerate(folds) for g in f}
                va = [c for c in pool if k_of[base[c]["key"]] == 0]
                tr = [c for c in pool if k_of[base[c]["key"]] != 0]
                tfold = H.folds_for(te_all, base, seed=3000 + r)
                for fs in ("IP/UDP",) + FSETS:
                    sc, _ = fit_score(V, fs, tr, va + te_all, base, Y)
                    t_src = s42.thresholds(sc, base, va, 1)[0]["fa10"]
                    D[(fs, "source fa10")].update(w2.parts_at(sc, base, te_all, t_src))
                    rate = r3.rate(sc, va, t_src, r3.mon_hours(base, va))
                    for k in range(cv.K):
                        ev = [c for c in te_all if tfold[c] == k]
                        ad = [c for c in te_all if tfold[c] != k]
                        if ev:
                            D[(fs, "rate-matched")].update(w2.parts_at(sc, base, ev,
                                                                       r3.rate_matched_threshold(sc, base, ad, rate)))
                same = np.mean([D[("IP/UDP", "source fa10")][c]["alarm_times"] == U4[r][c]["alarm_times"]
                                for c in te_all])
                assert same == 1.0, f"{app} {j} draw {r}: IP/UDP does not reproduce U4 ({same:.1%})"
                for key in P:
                    P[key].append(D[key])
                P_in.append({c: v for c, v in F.parts_for(stores[r], base, "random_forest", 1, "fa10").items()
                             if c in set(te_all)})
                aucs.append(auc_rows(V, base, tr, [(c, {f: x[Q.monitored(base[c]["n"])] for f, x in V[c].items()})
                                                   for c in te_all], dict(setting="u4", app=app, tertile=j, draw=r)))
                print(f"  u4 {app} {j} draw {r} ({time.time() - t0:.0f} s)", flush=True)
            for rule in ("source fa10", "rate-matched"):
                conds = {fs: P[(fs, rule)] for fs in ("IP/UDP",) + FSETS}
                conds["in-domain training (IP/UDP, labelled fa10)"] = P_in
                out += summarise(conds, te_all, {"IP/UDP": "ipudp",
                                                 "in-domain training (IP/UDP, labelled fa10)": "indomain"},
                                 dict(setting="throughput hold-out", app=app, tertile=j, threshold=rule))
    return out, aucs


# ------------------------------------------------------------------------------------------------ (d)
def run_realworld(t0):
    out, aucs = [], []
    for app in ("meet", "teams"):
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, _ = s42.load_app(app, "ipudp", F.CACHE)
        V = feature_views({c: base[c]["X"] for c in cids})
        RW = pickle.loads(Path(f"{F.CACHE}_realworld_{app}.pkl").read_bytes())
        caps = sorted(RW["X"])
        VR = feature_views({c: RW["X"][c] for c in caps})
        hrs = np.array([Q.monitored(len(RW["X"][c])).sum() / 3600 for c in caps])
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        al = {fs: [] for fs in ("IP/UDP",) + FSETS}
        lab = {fs: [] for fs in al}
        for r in F.DRAWS:
            st = F.load_store(app, draw=r)
            for k, fk in st["folds"].items():
                for fs in al:
                    sc, m = fit_score(V, fs, fk["tr"], fk["va"] + fk["te"], base, Y)
                    if fs == "IP/UDP":
                        assert all(np.array_equal(sc[c].astype(np.float32), fk["scores"][("random_forest", 1)][c])
                                   for c in fk["va"] + fk["te"]), f"{app} draw {r} fold {k}: refit differs"
                    t = H.fold_thresholds(sc, base, fk["va"], 1, rules=("fa10",))["fa10"]
                    cuts = np.cumsum([len(VR[c][fs]) for c in caps])[:-1]
                    srw = np.split(m.predict_proba(np.concatenate([VR[c][fs] for c in caps]))[:, 1], cuts)
                    al[fs].append(np.array([len(Q.alarm_list(s, t)) for s in srw], float))
                    lab[fs].append(sum(len(Q.alarm_list(sc[c], t)) for c in fk["te"]) /
                                   (sum(Q.monitored(base[c]["n"]).sum() for c in fk["te"]) / 3600))
                if k == 0:
                    aucs.append(auc_rows(V, base, fk["tr"], [(c, {f: x[Q.monitored(len(x))] for f, x in VR[c].items()})
                                                             for c in caps], dict(setting="real-world", app=app, draw=r)))
            print(f"  realworld {app} draw {r} ({time.time() - t0:.0f} s)", flush=True)
        Wc, nf = w2._cluster([RW["folder"][c] for c in caps])
        ref = None
        for fs in al:
            A = np.mean(al[fs], axis=0)
            with np.errstate(all="ignore"):
                bs = (Wc @ A) / (Wc @ hrs)
            row = dict(setting="real-world", app=app, condition=fs, captures=len(caps), folders=nf,
                       monitored_hours=float(hrs.sum()), alarms_per_hour=float(A.sum() / hrs.sum()),
                       lo=F.ci(bs)[0], hi=F.ci(bs)[1],
                       share_captures_with_alarm=float(np.mean(np.mean([a > 0 for a in al[fs]], axis=0))),
                       inlab_test_alarms_per_hour=float(np.mean(lab[fs])))
            if fs == "IP/UDP":
                ref = bs
            else:
                d = bs - ref
                row.update(minus_ipudp_lo=F.ci(d)[0], minus_ipudp_hi=F.ci(d)[1])
            out.append(row)
    return out, aucs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setting", required=True, choices=("inapp", "cross", "u4", "realworld"))
    a = ap.parse_args()
    t0 = time.time()
    out, aucs = {"inapp": run_inapp, "cross": run_cross, "u4": run_u4, "realworld": run_realworld}[a.setting](t0)
    T = pd.DataFrame(out)
    T.to_csv(F.OUT / f"v1_{a.setting}.csv", index=False)
    if aucs:
        pd.DataFrame(aucs).to_csv(F.OUT / f"v1_{a.setting}_auc.csv", index=False)
    F.write_meta(F.OUT / f"v1_{a.setting}_meta.json", f"V1 {a.setting}", t0, dict(
        feature="(x - median of previous 10 rows) / (|x| + |median| + 1e-12)", feature_sets=["IP/UDP"] + list(FSETS)))
    pd.set_option("display.width", 260)
    if aucs:
        A = pd.DataFrame(aucs)
        keys = [c for c in ("target", "app", "tertile") if c in A]
        print(A.groupby(keys)[["auc_IP/UDP", "auc_V1"]].mean().round(3))
    show = T[[c for c in T.columns if not c.endswith(("_lo", "_hi"))]].copy()
    for c in [c for c in show.columns if c.startswith(("share_ge3", "recall"))]:
        show[c] = (100 * show[c]).round(1)
    print(show.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
