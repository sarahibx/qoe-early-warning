"""W2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 6): adapting the model with unlabelled target traffic.

Methods: no adaptation; importance weighting (logistic domain classifier on standardised features, w = p/(1-p) x
n_source/n_target, clipped at min(p99, 10), forest retrained with sample weights); per-domain standardisation
(z-scores with each domain's own monitored-row mean and SD). Thresholds: R3 rate matching on the adaptation calls
(primary), W1 label-free conformal threshold at 10 FA/h (secondary). Settings: (a) cross-application (R3 folds),
(b) throughput hold-out (U4 source split; held-out tertile split into adaptation / evaluation folds, seed 3000 +
draw), (c) real-world captures (folder halves, seed 6000; alarm rate only). Diagnostics: out-of-fold domain AUC
(five call-grouped folds), effective sample size share, share of weights clipped.

Usage (from v2/): python 74_unlabelled_adaptation.py --setting cross|u4|realworld
Outputs: results/final/w2_<setting>.csv, w2_<setting>_diagnostics.csv (+ meta)
"""
import argparse
import importlib.util
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

import cv_helpers as H
import final_common as F
import qoe_common as Q

s42, cv = F.s42, F.cv
METHODS = ("no adaptation", "importance weighting", "per-domain standardisation")
RULES = ("rate-matched", "W1 label-free 10/h")


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r3 = _load("r3", "57_labelfree_calibration.py")
w1 = _load("w1", "72_guaranteed_threshold.py")
u4 = _load("u4", "67_throughput_shift.py")
t34 = r3.t34


# ------------------------------------------------------------------------------------------------ adaptation
def mon_rows(X, n):
    return X[Q.monitored(n)]


def domain_diag(Xs, gs, Xt, gt):
    """Out-of-fold AUC of a logistic source/target classifier (five call-grouped folds)."""
    X = np.vstack([Xs, Xt])
    y = np.r_[np.zeros(len(Xs)), np.ones(len(Xt))]
    g = np.r_[gs, gt]
    p = np.zeros(len(y))
    for tr, te in GroupKFold(5).split(X, y, g):
        sc = StandardScaler().fit(X[tr])
        lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X[tr]), y[tr])
        p[te] = lr.predict_proba(sc.transform(X[te]))[:, 1]
    return float(roc_auc_score(y, p))


def iw_weights(Xs, Xt):
    X = np.vstack([Xs, Xt])
    y = np.r_[np.zeros(len(Xs)), np.ones(len(Xt))]
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X), y)
    p = np.clip(lr.predict_proba(sc.transform(Xs))[:, 1], 1e-12, 1 - 1e-12)
    w = p / (1 - p) * len(Xs) / len(Xt)
    cap = min(float(np.percentile(w, 99)), 10.0)
    clipped = float(np.mean(w > cap))
    w = np.minimum(w, cap)
    return w, dict(ess_share=float(w.sum() ** 2 / (w ** 2).sum() / len(w)), clipped_share=clipped, clip_at=cap)


class Adapted:
    """Fits one method on source training rows (+ unlabelled target rows); scores calls of either domain."""

    def __init__(self, method, Xs, ys, Xs_mon, Xt_mon, fitted_none=None):
        self.method, self.info = method, {}
        if method == "no adaptation":
            self.m = fitted_none if fitted_none is not None else s42.rf().fit(Xs, ys)
        elif method == "importance weighting":
            w, self.info = iw_weights(Xs, Xt_mon)
            self.m = s42.rf().fit(Xs, ys, sample_weight=w)
        else:
            self.mu_s, self.sd_s = Xs_mon.mean(0), Xs_mon.std(0)
            self.mu_t, self.sd_t = Xt_mon.mean(0), Xt_mon.std(0)
            self.sd_s[self.sd_s == 0] = 1.0
            self.sd_t[self.sd_t == 0] = 1.0
            self.m = s42.rf().fit((Xs - self.mu_s) / self.sd_s, ys)

    def score(self, Xlist, domain):
        cuts = np.cumsum([len(x) for x in Xlist])[:-1]
        X = np.concatenate(Xlist)
        if self.method == "per-domain standardisation":
            X = (X - self.mu_s) / self.sd_s if domain == "source" else (X - self.mu_t) / self.sd_t
        return np.split(self.m.predict_proba(X)[:, 1], cuts)


def thresholds_for(sc, base, va, adapt):
    """Source fa10 threshold and its validation alarm rate; label-free thresholds on the adaptation calls."""
    t_src = H.fold_thresholds(sc, base, va, 1, rules=("fa10",))["fa10"]
    r = r3.rate(sc, va, t_src, r3.mon_hours(base, va))
    t_match = r3.rate_matched_threshold(sc, base, adapt, r)
    paths = [w1.call_path(sc[c], None, None, labelled=False) for c in adapt]
    t_w1 = w1.threshold(paths, "label-free", 10, "CRC")
    return dict(source=t_src, **{"rate-matched": t_match, "W1 label-free 10/h": t_w1}), r


def parts_at(sc, base, calls, t):
    return {c: Q.score_call(Q.alarm_list(sc[c], t) if np.isfinite(t) else np.array([], int), base[c]["on"],
                            base[c]["v"], 1) for c in calls}


# ------------------------------------------------------------------------------------------------ summaries
def summarise(conds, ids, refs, extra):
    """conds: name -> list over draws of cid -> part; refs: names to pair against."""
    W = F.weights(len(ids))
    R = {k: F.five_draw(v, ids, W) for k, v in conds.items()}
    rows = []
    for k in conds:
        row = dict(extra, condition=k)
        for m in ("share_ge3", "fa_per_hour", "recall"):
            lo, hi = F.ci(R[k][m][2])
            row.update({m: R[k][m][0], f"{m}_lo": lo, f"{m}_hi": hi})
        for ref in refs:
            if ref == k or ref not in R:
                continue
            tag = "none" if ref.startswith("no adaptation") else "indomain"
            for m in ("share_ge3", "fa_per_hour"):
                lo, hi = F.ci(R[k][m][2] - R[ref][m][2])
                row.update({f"{m}_minus_{tag}": R[k][m][0] - R[ref][m][0], f"{m}_minus_{tag}_lo": lo,
                            f"{m}_minus_{tag}_hi": hi})
        rows.append(row)
    return rows


def rowsets(base, ids):
    return {c: base[c]["X"] for c in ids}


# ------------------------------------------------------------------------------------------------ (a) cross-app
def run_cross(t0):
    base = t34.build("../manifest.csv", F.CACHE)
    Y = {c: Q.make_targets(d["n"], d["on"], 1, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in t34.APPS}
    TR = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in F.DRAWS]
    R3 = [pickle.load(open(F.OUT / "r3" / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    out, diag, repro = [], [], []
    for T in t34.APPS:
        S = "teams" if T == "meet" else "meet"
        P = {(m, rule): [] for m in METHODS for rule in RULES}
        for r in F.DRAWS:
            D = {k: {} for k in P}
            fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + r, balance_ids=ids[T])
            for k in range(cv.K):
                te = [c for c in ids[T] if fold_of[c] == k]
                pool = [c for c in ids[T] if fold_of[c] != k]
                tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
                va = [c for c in ids[S] if fold_of[c] == (k + 1) % cv.K]
                Xs = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                ys = np.concatenate([Y[c][base[c]["v"]] for c in tr])
                Xs_mon = np.concatenate([mon_rows(base[c]["X"], base[c]["n"]) for c in tr])
                Xt_mon = np.concatenate([mon_rows(base[c]["X"], base[c]["n"]) for c in pool])
                gs = np.concatenate([[c] * int(base[c]["v"].sum()) for c in tr])
                gt = np.concatenate([[c] * int(Q.monitored(base[c]["n"]).sum()) for c in pool])
                dg = dict(setting="cross", target=T, draw=r, fold=k, auc=domain_diag(Xs, gs, Xt_mon, gt))
                for meth in METHODS:
                    A = Adapted(meth, Xs, ys, Xs_mon, Xt_mon)
                    sc = dict(zip(va, A.score([base[c]["X"] for c in va], "source")))
                    sc.update(zip(te + pool, A.score([base[c]["X"] for c in te + pool], "target")))
                    thr, _ = thresholds_for(sc, base, va, pool)
                    for rule in RULES:
                        D[(meth, rule)].update(parts_at(sc, base, te, thr[rule]))
                    if meth == "importance weighting":
                        dg.update(A.info)
                diag.append(dg)
            for key in P:
                P[key].append(D[key])
            ref = R3[r][T]["parts"][("label-free (matched)", "all", 0)]
            same = np.mean([D[("no adaptation", "rate-matched")][c]["alarm_times"] == ref[c]["alarm_times"]
                            for c in ids[T]])
            repro.append(dict(target=T, draw=r, share_calls_identical_to_R3=float(same)))
            print(f"  cross {T} draw {r} ({time.time() - t0:.0f} s); R3 reproduced in {same:.1%} of calls", flush=True)
        order = TR[0][(T, "order")]
        for rule in RULES:
            conds = {m: P[(m, rule)] for m in METHODS}
            conds["in-domain training (labelled fa10)"] = [t[(T, "parts")][("in-app", "fa10")] for t in TR]
            out += summarise(conds, order, ["no adaptation", "in-domain training (labelled fa10)"],
                             dict(setting="cross-application", target=T, threshold=rule))
    return out, diag, dict(r3_reproduction=repro)


# ------------------------------------------------------------------------------------------------ (b) U4
def run_u4(t0):
    out, diag, repro = [], [], []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        tert, _ = u4.tertiles(cids)
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        stores = [F.load_store(app, draw=r) for r in F.DRAWS]
        U4 = [pickle.load(open(F.OUT / "u4" / f"draw{r}.pkl", "rb"))[app] for r in F.DRAWS]
        for j in u4.TERT:
            te_all = sorted(c for c in cids if tert[c] == j)
            P = {(m, rule): [] for m in METHODS for rule in RULES}
            P_u4, P_in = [], []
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
                Xs = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                ys = np.concatenate([Y[c][base[c]["v"]] for c in tr])
                Xs_mon = np.concatenate([mon_rows(base[c]["X"], base[c]["n"]) for c in tr])
                gs = np.concatenate([[c] * int(base[c]["v"].sum()) for c in tr])
                none = s42.rf().fit(Xs, ys)
                # U4's own condition (labelled source fa10) must reproduce
                sc0 = dict(zip(va + te_all, Adapted("no adaptation", Xs, ys, None, None, none).score(
                    [base[c]["X"] for c in va + te_all], "source")))
                t_u4 = s42.thresholds(sc0, base, va, 1)[0]["fa10"]
                pu = parts_at(sc0, base, te_all, t_u4)
                same = np.mean([pu[c]["alarm_times"] == U4[r][c]["alarm_times"] for c in te_all])
                repro.append(dict(app=app, tertile=j, draw=r, share_calls_identical_to_U4=float(same)))
                P_u4.append(pu)
                P_in.append({c: v for c, v in F.parts_for(stores[r], base, "random_forest", 1, "fa10").items()
                             if c in set(te_all)})
                tfold = H.folds_for(te_all, base, seed=3000 + r)
                for k in range(cv.K):
                    ev = [c for c in te_all if tfold[c] == k]
                    ad = [c for c in te_all if tfold[c] != k]
                    if not ev:
                        continue
                    Xt_mon = np.concatenate([mon_rows(base[c]["X"], base[c]["n"]) for c in ad])
                    gt = np.concatenate([[c] * int(Q.monitored(base[c]["n"]).sum()) for c in ad])
                    dg = dict(setting="u4", app=app, tertile=j, draw=r, fold=k, auc=domain_diag(Xs, gs, Xt_mon, gt))
                    for meth in METHODS:
                        A = Adapted(meth, Xs, ys, Xs_mon, Xt_mon, fitted_none=none)
                        sc = dict(zip(va, A.score([base[c]["X"] for c in va], "source")))
                        sc.update(zip(ev + ad, A.score([base[c]["X"] for c in ev + ad], "target")))
                        thr, _ = thresholds_for(sc, base, va, ad)
                        for rule in RULES:
                            D[(meth, rule)].update(parts_at(sc, base, ev, thr[rule]))
                        if meth == "importance weighting":
                            dg.update(A.info)
                    diag.append(dg)
                for key in P:
                    P[key].append(D[key])
                print(f"  u4 {app} {j} draw {r} ({time.time() - t0:.0f} s); U4 reproduced in {same:.1%}", flush=True)
            for rule in RULES:
                conds = {m: P[(m, rule)] for m in METHODS}
                conds["U4 labelled source threshold (fa10)"] = P_u4
                conds["in-domain training (labelled fa10)"] = P_in
                out += summarise(conds, te_all, ["no adaptation", "in-domain training (labelled fa10)"],
                                 dict(setting="throughput hold-out", app=app, tertile=j, threshold=rule))
    return out, diag, dict(u4_reproduction=repro)


# ------------------------------------------------------------------------------------------------ (c) real world
def run_realworld(t0):
    out, diag = [], []
    for app in ("meet", "teams"):
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, _ = s42.load_app(app, "ipudp", F.CACHE)
        RW = pickle.loads(Path(f"{F.CACHE}_realworld_{app}.pkl").read_bytes())
        caps = sorted(RW["X"])
        folders = sorted(set(RW["folder"][c] for c in caps))
        perm = np.random.default_rng(6000).permutation(len(folders))
        ad_f = {folders[i] for i in perm[: len(folders) // 2]}
        ad = [c for c in caps if RW["folder"][c] in ad_f]
        ev = [c for c in caps if RW["folder"][c] not in ad_f]
        Xt_mon = np.concatenate([mon_rows(RW["X"][c], len(RW["X"][c])) for c in ad])
        gt = np.concatenate([[c] * int(Q.monitored(len(RW["X"][c])).sum()) for c in ad])
        hrs = np.array([Q.monitored(len(RW["X"][c])).sum() / 3600 for c in ev])
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        al = {m: [] for m in METHODS}
        lab = {m: [] for m in METHODS}
        for r in F.DRAWS:
            st = F.load_store(app, draw=r)
            for k, fk in st["folds"].items():
                tr, va, te = fk["tr"], fk["va"], fk["te"]
                Xs = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
                ys = np.concatenate([Y[c][base[c]["v"]] for c in tr])
                Xs_mon = np.concatenate([mon_rows(base[c]["X"], base[c]["n"]) for c in tr])
                gs = np.concatenate([[c] * int(base[c]["v"].sum()) for c in tr])
                dg = dict(setting="realworld", app=app, draw=r, fold=k, auc=domain_diag(Xs, gs, Xt_mon, gt))
                for meth in METHODS:
                    A = Adapted(meth, Xs, ys, Xs_mon, Xt_mon)
                    sv = A.score([base[c]["X"] for c in va + te], "source")
                    sc = dict(zip(va + te, sv))
                    if meth == "no adaptation":
                        assert all(np.array_equal(sc[c].astype(np.float32), fk["scores"][("random_forest", 1)][c])
                                   for c in va + te), f"{app} draw {r} fold {k}: refit differs from the score store"
                    t = H.fold_thresholds(sc, base, va, 1, rules=("fa10",))["fa10"]
                    srw = A.score([RW["X"][c] for c in ev], "target")
                    al[meth].append(np.array([len(Q.alarm_list(s, t)) for s in srw], float))
                    lab[meth].append(sum(len(Q.alarm_list(sc[c], t)) for c in te) /
                                     (sum(Q.monitored(base[c]["n"]).sum() for c in te) / 3600))
                    if meth == "importance weighting":
                        dg.update(A.info)
                diag.append(dg)
            print(f"  realworld {app} draw {r} ({time.time() - t0:.0f} s)", flush=True)
        Wc, nf = _cluster([RW["folder"][c] for c in ev])
        base_rate = None
        for meth in METHODS:
            A_ = np.mean(al[meth], axis=0)
            with np.errstate(all="ignore"):
                bs = (Wc @ A_) / (Wc @ hrs)
            rate = float(A_.sum() / hrs.sum())
            row = dict(setting="real-world", app=app, condition=meth, evaluation_captures=len(ev),
                       evaluation_folders=nf, adaptation_captures=len(ad), monitored_hours=float(hrs.sum()),
                       alarms_per_hour=rate, lo=F.ci(bs)[0], hi=F.ci(bs)[1],
                       share_captures_with_alarm=float(np.mean(np.mean([a > 0 for a in al[meth]], axis=0))),
                       inlab_test_alarms_per_hour=float(np.mean(lab[meth])))
            if meth == "no adaptation":
                base_rate = (A_, bs)
            else:
                d = bs - base_rate[1]
                row.update(minus_none=rate - float(base_rate[0].sum() / hrs.sum()), minus_none_lo=F.ci(d)[0],
                           minus_none_hi=F.ci(d)[1])
            out.append(row)
    return out, diag, {}


def _cluster(groups, B=F.B):
    u = sorted(set(groups))
    Rg = np.random.default_rng(F.cv.BOOT_SEED).integers(0, len(u), (B, len(u)))
    Wg = np.stack([np.bincount(x, minlength=len(u)) for x in Rg]).astype(float)
    pos = {g: i for i, g in enumerate(u)}
    return Wg[:, [pos[g] for g in groups]], len(u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setting", required=True, choices=("cross", "u4", "realworld"))
    a = ap.parse_args()
    t0 = time.time()
    out, diag, extra = {"cross": run_cross, "u4": run_u4, "realworld": run_realworld}[a.setting](t0)
    T, D = pd.DataFrame(out), pd.DataFrame(diag)
    T.to_csv(F.OUT / f"w2_{a.setting}.csv", index=False)
    D.to_csv(F.OUT / f"w2_{a.setting}_diagnostics.csv", index=False)
    F.write_meta(F.OUT / f"w2_{a.setting}_meta.json", f"W2 {a.setting}", t0, dict(
        clip="min(p99, 10)", logistic_C=1.0, auc="out-of-fold, five call-grouped folds",
        tertile_split_seed="3000 + draw", realworld_split_seed=6000, **extra))
    pd.set_option("display.width", 260)
    keys = [c for c in ("target", "app", "tertile") if c in D]
    print(D.groupby(keys)[[c for c in ("auc", "ess_share", "clipped_share", "clip_at") if c in D]].mean().round(3))
    show = T[[c for c in T.columns if not c.endswith(("_lo", "_hi"))]].copy()
    for c in [c for c in show.columns if c.startswith(("share_ge3", "recall"))]:
        show[c] = (100 * show[c]).round(1)
    print(show.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
