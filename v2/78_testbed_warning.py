"""X1 step 2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: early warning on the real-network Teams calls (MMSys 2024 testbed).

Reads the per-second data saved by 77_testbed_feasibility.py (no call is re-read) and its onset rule.
Stage A (--lag): label lag L* from pooled correlations of first differences (quality vs receiving rate), primary shift
S = max(L*, 0); written before any model is fitted. Stage B (--run): random forest (main settings) on 20 IP/UDP-analogue
features (25 with the RTP-equivalent features), block folds (100 call numbers), five draws, fa10 thresholds on
validation, vcaml scoring; random alarms, byte-rate rule, shuffled-label control, decline start, shift and drop
sensitivities. --summary: tables from the saved parts (block and call-level bootstrap, B = 2000, seed 12345).

Usage (from v2/): python 78_testbed_warning.py --lag ; ... --run ; ... --summary
Outputs: results/final/x1_testbed/x1_step2_lag.csv, x1_step2_lag_calls.csv, x1_step2.csv, x1_step2_decline.csv (+ meta);
per-fold parts in <cache>_x1s2/ (not in git)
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

_spec = importlib.util.spec_from_file_location("x1", Path(__file__).with_name("77_testbed_feasibility.py"))
x1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(x1)
s42, cv = F.s42, F.cv

OUT = x1.OUT
PARTS = Path(f"{F.CACHE}_x1s2")
STARTUP = x1.STARTUP
IPUDP, RTP = [0, 1, 2, 8, 9], [10, 11, 12, 13, 14]
CTX = {"pkts": 1, "bytes": 2, "iat_mean": 8}          # analogues of vcaml's add_context columns (bursts: none)
BUDGETS = (5, 10, 20)
LAGS = range(-5, 6)


def load():
    D = pickle.loads(Path(f"{F.CACHE}_testbed.pkl").read_bytes())
    S = pd.read_csv(OUT / "x1_sample.csv")
    ids = sorted(f"{a}/{m}" for a, m in zip(S.archive, S.member))
    assert set(ids) == set(D), "cache and sample list differ"
    return D, ids


def block(cid):
    return int(cid.split("/")[1].split(".")[0]) // 100


# ------------------------------------------------------------------------------------------------ stage A
def lag(D, ids):
    num = {L: [] for L in LAGS}
    per_call = []
    for c in ids:
        q = D[c]["q"].astype(float)
        r = np.nan_to_num(D[c]["mean15"][:, 0].astype(float))
        dq, dr = np.diff(q, prepend=np.nan), np.diff(r, prepend=np.nan)
        dq[:STARTUP], dr[:STARTUP] = np.nan, np.nan
        n = len(q)
        for L in LAGS:
            t = np.arange(max(STARTUP, STARTUP + L), min(n, n + L))
            a, b = dq[t], dr[t - L]
            ok = np.isfinite(a) & np.isfinite(b)
            num[L].append(np.stack([a[ok], b[ok]], 1))
        bl, c0 = Q.best_lag(dq, dr, 5)
        per_call.append(dict(call=c, best_lag=bl, corr_lag0=c0))
    rows = []
    for L in LAGS:
        P = np.concatenate(num[L])
        rows.append(dict(lag_s=L, corr=float(np.corrcoef(P[:, 0], P[:, 1])[0, 1]), pairs=len(P)))
    T = pd.DataFrame(rows)
    Ls = int(T.loc[T["corr"].idxmax(), "lag_s"])
    T["chosen_L"] = Ls
    T["primary_shift_S"] = max(Ls, 0)
    T.to_csv(OUT / "x1_step2_lag.csv", index=False)
    pd.DataFrame(per_call).to_csv(OUT / "x1_step2_lag_calls.csv", index=False)
    print(T.round(4).to_string(index=False))
    print(pd.DataFrame(per_call).best_lag.value_counts().sort_index().to_string())
    return max(Ls, 0)


def primary_shift():
    return int(pd.read_csv(OUT / "x1_step2_lag.csv")["primary_shift_S"].iloc[0])


# ------------------------------------------------------------------------------------------------ data
def shift(q, S):
    if S == 0:
        return q
    pad = np.full(min(abs(S), len(q)), np.nan)
    return np.concatenate([q[S:], pad]) if S > 0 else np.concatenate([pad, q[:S]])


def features(d):
    M = np.nan_to_num(d["mean15"].astype(float))
    X = pd.DataFrame(M[:, IPUDP], columns=["rate", "pkts", "bytes", "iat_mean", "iat_std"])
    for name, j in CTX.items():
        s = pd.Series(M[:, j])
        med10 = s.shift(1).rolling(10, min_periods=3).median()
        X[f"{name}_rel10"] = (s / (med10 + 1e-9)).where(med10.notna(), 1.0)
        X[f"{name}_m3"] = s.rolling(3, min_periods=1).mean()
        X[f"{name}_m5"] = s.rolling(5, min_periods=1).mean()
        X[f"{name}_std5"] = s.rolling(5, min_periods=2).std()
        X[f"{name}_slope5"] = (s - s.shift(4)) / 4.0
    X = X.replace([np.inf, -np.inf], 0.0).fillna(0.0)
    ip = X.to_numpy(float)
    return ip, np.hstack([ip, M[:, RTP]]), X["bytes_rel10"].to_numpy(float)


def labels(q, drop):
    rows = x1.onsets(q, drop, x1.DROPS[drop])
    n = len(q)
    v = np.ones(n, bool)
    v[:STARTUP] = False
    v[np.isnan(q)] = False
    ep = np.zeros(n, bool)
    for r in rows:
        ep[r["t"]:r["t"] + r["episode_s"]] = True
    v[ep] = False
    on = np.array([r["t"] for r in rows], int)
    return dict(on=on, v=v, ep=ep, bases=np.array([r["baseline"] for r in rows]), n=n)


def decline_start(q, t, b, ep, rec=0.25):
    s = t
    while True:
        u = s - 1
        if u < STARTUP or np.isnan(q[u]) or ep[u] or not q[u] < b - rec:
            return s
        s = u


def build(D, ids, S, drop):
    base = {}
    for c in ids:
        q = shift(D[c]["q"].astype(float), S)
        lab = labels(q, drop)
        ip, rt, br = features(D[c])
        lab.update(X={"ipudp": ip, "rtp": rt}, br=br, key=block(c), policy=D[c]["policy"],
                   decline=np.array([decline_start(q, int(t), b, lab["ep"]) for t, b in zip(lab["on"], lab["bases"])],
                                    int))
        base[c] = lab
    return base


# ------------------------------------------------------------------------------------------------ stage B
def thresholds(sc, base, va, h):
    vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
    rows = cv.val_table(vs, vv, vo, h, cv.cands(vs, vv))
    return {f"fa{b}": cv.budget_thr(rows, b) for b in BUDGETS}


def with_decline(p, d):
    """Adds counts of credited onsets whose warning before the decline start is >= 0, 1, 3 s."""
    w = [dd - (t - lead) - 1 - Q.PROCESSING_S for t, lead, dd in zip(p["onsets"], p["onset_leads"], d["decline"])
         if lead is not None]
    p.update({f"dec_ge{x}": sum(1 for v in w if v >= x) for x in (0, 1, 3)})
    return p


def run_cond(name, base, ids, settings, hs, shuffle=False):
    """One label configuration: per draw, per method key (setting, method, h, rule) -> {cid: part}."""
    PARTS.mkdir(exist_ok=True)
    out = []
    ge = {}
    for c in ids:
        ge[base[c]["key"]] = ge.get(base[c]["key"], 0) + len(base[c]["on"])
    for r in F.DRAWS:
        f = PARTS / f"{name}_draw{r}.pkl"
        if f.exists():
            out.append(pickle.loads(f.read_bytes()))
            continue
        t0 = time.time()
        rng = np.random.default_rng(2000 + r)
        folds = cv.make_folds(ge, rng, cv.K)
        k_of = {g: i for i, fo in enumerate(folds) for g in fo}
        fold_of = {c: k_of[base[c]["key"]] for c in ids}
        rsc = {c: rng.random(base[c]["n"]) for c in ids}
        tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in ids}
        P = {}
        for k in range(cv.K):
            te = [c for c in ids if fold_of[c] == k]
            va = [c for c in ids if fold_of[c] == (k + 1) % cv.K]
            tr = [c for c in ids if fold_of[c] not in (k, (k + 1) % cv.K)]
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            donor = None
            if shuffle:
                perm = np.random.default_rng(3000 + 10 * r + k).permutation(len(tr))
                donor = {c: tr[perm[i]] for i, c in enumerate(tr)}
            for h in hs:
                ytr = []
                for c in tr:
                    on = base[c]["on"] if donor is None else \
                        np.array([t for t in base[donor[c]]["on"] if t < base[c]["n"]], int)
                    ytr.append(Q.make_targets(base[c]["n"], on, h, Q.LEAD_MAX_S)[base[c]["v"]])
                ytr = np.concatenate(ytr)
                sc = {}
                for st in settings:
                    m = s42.rf().fit(np.concatenate([base[c]["X"][st][base[c]["v"]] for c in tr]), ytr)
                    p = m.predict_proba(np.concatenate([base[c]["X"][st] for c in vt]))[:, 1]
                    sc[(st, "shuffled-label forest" if shuffle else "random forest")] = dict(zip(vt, np.split(p, cuts)))
                if not shuffle:
                    sc[("ipudp", "random alarms")], sc[("ipudp", "byte-rate rule")] = rsc, tcs
                for (st, meth), s in sc.items():
                    for rule, thr in thresholds(s, base, va, h).items():
                        dst = P.setdefault((st, meth, h, rule), {})
                        for c in te:
                            dst[c] = with_decline(Q.score_call(Q.alarm_list(s[c], thr), base[c]["on"], base[c]["v"], h),
                                                  base[c])
        f.write_bytes(pickle.dumps(P))
        out.append(P)
        print(f"  {name} draw {r} ({time.time() - t0:.0f} s)", flush=True)
    return out


def conditions(S):
    sens = sorted({0, S - 1, S + 1} - {S})
    C = [("primary", S, 0.5, ("ipudp", "rtp"), (1, 3, 5), False),
         ("shuffle", S, 0.5, ("ipudp",), (1,), True),
         ("drop1.0", S, 1.0, ("ipudp",), (1,), False)]
    C += [(f"shift{x:+d}", x, 0.5, ("ipudp",), (1,), False) for x in sens]
    return C


def run():
    D, ids = load()
    S = primary_shift()
    for name, sh, drop, settings, hs, shuffle in conditions(S):
        t0 = time.time()
        base = build(D, ids, sh, drop)
        print(f"{name}: shift {sh}, drop {drop}, onsets {sum(len(base[c]['on']) for c in ids)} "
              f"in {sum(len(base[c]['on']) > 0 for c in ids)} calls", flush=True)
        run_cond(name, base, ids, settings, hs, shuffle)
        print(f"{name} done ({time.time() - t0:.0f} s)", flush=True)


# ------------------------------------------------------------------------------------------------ summary
def dec_metrics(P, ids, W):
    pts, bss = [], []
    for p in P:
        ev = np.array([p[c]["events"] for c in ids], float)
        cnt = {x: np.array([p[c][f"dec_ge{x}"] for c in ids], float) for x in (0, 1, 3)}
        pts.append({x: cnt[x].sum() / ev.sum() for x in cnt})
        E = W @ ev
        with np.errstate(all="ignore"):
            bss.append({x: np.where(E > 0, (W @ cnt[x]) / E, np.nan) for x in cnt})
    return {x: (float(np.mean([p[x] for p in pts])), np.nanmean(np.stack([b[x] for b in bss]), 0)) for x in (0, 1, 3)}


def summary():
    t0 = time.time()
    D, ids = load()
    S = primary_shift()
    rows, drows = [], []
    for name, sh, drop, settings, hs, shuffle in conditions(S):
        P = [pickle.loads((PARTS / f"{name}_draw{r}.pkl").read_bytes()) for r in F.DRAWS]
        groups = [("all policies (primary)", ids)] + [
            (f"policy {p}" + (" (best-performing policy, challenge paper)" if p == "v1" else ""),
             [c for c in ids if D[c]["policy"] == p]) for p in sorted({D[c]["policy"] for c in ids})]
        if name != "primary":
            groups = groups[:1]
        R = {}
        for g, gid in groups:
            Wb = cv.boot_weights([block(c) for c in gid], F.B)
            Wc = F._weights(len(gid), F.B)
            for key in P[0]:
                parts = [p[key] for p in P]
                R[(g, key)] = (F.five_draw(parts, gid, Wb), F.five_draw(parts, gid, Wc))
            for key in P[0]:
                parts = [p[key] for p in P]
                st, meth, h, rule = key
                row = dict(condition=name, shift_s=sh, drop=drop, group=g, setting=st, method=meth, h=h, rule=rule,
                           calls=len(gid), onsets=int(sum(parts[0][c]["events"] for c in gid)))
                for m in ("share_ge3", "share_ge5", "recall", "fa_per_hour", "precision"):
                    rb, rc = R[(g, key)]
                    row[m] = rb[m][0]
                    row[f"{m}_lo"], row[f"{m}_hi"] = F.ci(rb[m][2])
                    if m == "share_ge3":
                        row["share_ge3_call_lo"], row["share_ge3_call_hi"] = F.ci(rc[m][2])
                        row["share_ge3_draws"] = " ".join(f"{x:.4f}" for x in rb[m][1])
                refs = []
                if meth == "random forest":
                    refs = [(("ipudp", "random alarms", h, rule), "random"), (("ipudp", "byte-rate rule", h, rule), "byte")]
                    if st == "rtp":
                        refs.append((("ipudp", "random forest", h, rule), "ipudp"))
                for ref, tag in refs:
                    if (g, ref) in R:
                        for j, lab in ((0, ""), (1, "_call")):
                            d = R[(g, key)][j]["share_ge3"][2] - R[(g, ref)][j]["share_ge3"][2]
                            row[f"share_ge3_minus_{tag}{lab}"] = R[(g, key)][j]["share_ge3"][0] - R[(g, ref)][j]["share_ge3"][0]
                            row[f"share_ge3_minus_{tag}{lab}_lo"], row[f"share_ge3_minus_{tag}{lab}_hi"] = F.ci(d)
                rows.append(row)
            if name == "primary" and g.startswith("all"):
                for key in [k for k in P[0] if k[2] == 1 and k[3] == "fa10"]:
                    dm = dec_metrics([p[key] for p in P], gid, Wb)
                    drows.append(dict(setting=key[0], method=key[1], h=1, rule="fa10",
                                      **{f"decline_ge{x}": dm[x][0] for x in dm},
                                      **{f"decline_ge{x}_lo": F.ci(dm[x][1])[0] for x in dm},
                                      **{f"decline_ge{x}_hi": F.ci(dm[x][1])[1] for x in dm},
                                      onset_ge3=R[(g, key)][0]["share_ge3"][0]))
        if name == "shuffle":                                    # shuffled control minus random alarms (primary run)
            Pp = [pickle.loads((PARTS / f"primary_draw{r}.pkl").read_bytes()) for r in F.DRAWS]
            Wb = cv.boot_weights([block(c) for c in ids], F.B)
            a = F.five_draw([p[("ipudp", "shuffled-label forest", 1, "fa10")] for p in P], ids, Wb)["share_ge3"]
            b = F.five_draw([p[("ipudp", "random alarms", 1, "fa10")] for p in Pp], ids, Wb)["share_ge3"]
            for row in rows:
                if row["condition"] == "shuffle" and row["rule"] == "fa10":
                    row["share_ge3_minus_random"] = a[0] - b[0]
                    row["share_ge3_minus_random_lo"], row["share_ge3_minus_random_hi"] = F.ci(a[2] - b[2])
    T = pd.DataFrame(rows)
    T.to_csv(OUT / "x1_step2.csv", index=False)
    pd.DataFrame(drows).to_csv(OUT / "x1_step2_decline.csv", index=False)
    F.write_meta(OUT / "x1_step2_meta.json", "X1 step 2", t0, dict(
        bootstrap=f"block-level (blocks of 100 call numbers; call-level alongside), B = {F.B}, seed {cv.BOOT_SEED}",
        primary_shift_s=S, groups="blocks of 100 consecutive call numbers (folds and primary bootstrap)",
        features=dict(ipudp=20, rtp=25), budgets=list(BUDGETS),
        note="'constants' are the vcaml defaults of final_common; the X1 onset rule is in x1_meta.json"))
    pd.set_option("display.width", 250)
    show = T[(T.rule == "fa10")][["condition", "group", "setting", "method", "h", "onsets", "share_ge3", "share_ge3_lo",
                                  "share_ge3_hi", "fa_per_hour", "recall"] +
                                 [c for c in T.columns if c.startswith("share_ge3_minus") and not c.endswith(("lo", "hi"))]]
    print(show.round(3).to_string(index=False))
    print(pd.DataFrame(drows).round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lag", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.lag:
        lag(*load())
    if a.run:
        run()
    if a.summary:
        summary()


if __name__ == "__main__":
    main()
