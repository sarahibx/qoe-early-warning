"""Item 6 -- grouped K-fold CV with pooled test onsets, call-level bootstrap CIs, and
false-alarm-matched comparison (recall vs FA/hour curves, cumulative lead time).

Protocol
  * folds are built over GROUPS (in_lab: impairment-profile id, shared by the same script run on
    several apps; otherwise the manifest group); onsets are balanced across folds greedily.
  * for fold k: test = fold k, validation = fold k+1, train = the other folds (60/20/20, as in 03).
    Model and alarm threshold never see the test calls.
  * every call is a test call exactly once, so all onsets are pooled (no per-split test sets).
  * CIs: call-level (cluster) bootstrap over the pooled test calls; the SAME resampling indices are
    used for every method, so paired differences are valid.
  * threshold rules per (method, horizon):
      valF1 : max event-F1 on the validation fold, ties -> fewer false alarms (Q.pick_threshold)
      faNN  : largest recall on validation subject to <= NN false alarms/hour (realised test FA/h differs)
  * alarm policy (Q.alarm_list): score >= threshold, then the 5 s cooldown, on every second after the first
    10 s -- no label involved. The label mask only decides, in Q.score_call, which unmatched alarms are
    false (alarms in degraded / unlabelled seconds are reported as deg_alarms); fa_per_hour_strict counts every
    unmatched alarm over every monitored hour.
  * recall at 5/10/20 FA/h (cv_<tag>_fa_matched.csv): `recall` uses the faNN threshold chosen on validation,
    with the FA/h reached on test beside it; `oracle_recall` is read off the pooled out-of-fold test curve
    (threshold-free, like a ROC read-out; not a deployable operating point).
  * lead-time CDF: from the h=1 model at the fa20 rule, fraction of onsets with some alarm >= x s ahead.

Usage: python 05_cv_eval.py --manifest manifest.csv --app meet --dataset in_lab --out results/ --cache <dir>
"""
import argparse
import json
import re
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import qoe_common as Q

warnings.filterwarnings("ignore")
HORIZONS = (1, 3, 5)
K = 5
RULES = {"valF1": None, "fa5": 5, "fa10": 10, "fa20": 20}
METHODS = ["majority", "random", "traffic_change", "logreg", "random_forest", "hgb", "telemetry_rf", "telemetry_rf_d0"]
CURVE_METHODS = METHODS[1:]
REAL = ["traffic_change", "logreg", "random_forest", "hgb", "telemetry_rf", "telemetry_rf_d0"]   # compared pairwise / rate-matched
LEARNED = ["logreg", "random_forest", "hgb", "telemetry_rf", "telemetry_rf_d0"]
# input matrix per learned method: "X" = observer features (default); "T" / "T0" = privileged receiver telemetry
# (Q.telemetry_features) with a 1 s export delay (primary, PROTOCOL_V2.md section 6) / no delay (deviation 1:
# optimistic, the label of row s may come from a stats sample up to 0.5 s after the decision time)
FEATURES_OF = {"telemetry_rf": "T", "telemetry_rf_d0": "T0"}
COL = {"random": "#7f7f7f", "traffic_change": "#E69F00", "logreg": "#0072B2",
       "random_forest": "#D55E00", "hgb": "#009E73", "telemetry_rf": "#CC79A7", "telemetry_rf_d0": "#56B4E9"}
BUDGETS = (5, 10, 20)
BOOT_SEED = 12345
N_RANDOM_SEEDS = 100      # E8: the validation-rate random control is averaged over this many seeds
AVG_FIELDS = ("warned", "alarms", "hit_alarms", "deg_alarms", "false_alarms", "dup_alarms") + \
    tuple(f"warned_dw{x}" for x in Q.DW_SHARES)


# ------------------------------------------------------------------ helpers
def group_key(row, by):
    if by == "profile" and row["dataset"] == "in_lab":
        return re.sub(r"^\d{4}-\d{2}-\d{2}_(meet|teams|webex)_", "", Path(row["net_csv"]).parent.name)
    return row["group"]


def make_folds(ge, rng, k):
    gs = list(ge)
    rng.shuffle(gs)
    with_ev = sorted([g for g in gs if ge[g] > 0], key=lambda g: -ge[g])
    no_ev = [g for g in gs if ge[g] == 0]
    folds, ev, n = [set() for _ in range(k)], [0] * k, [0] * k
    for g in with_ev:
        i = min(range(k), key=lambda j: (ev[j], n[j]))
        folds[i].add(g)
        ev[i] += ge[g]
        n[i] += 1
    for g in no_ev:                      # event-free groups only balance fold size
        i = min(range(k), key=lambda j: n[j])
        folds[i].add(g)
        n[i] += 1
    return folds


def cands(scores, valids):
    allv = np.concatenate([s[v] for s, v in zip(scores, valids)])
    if len(allv) == 0:
        return np.array([0.5])
    q = np.concatenate([np.linspace(0.5, 0.99, 50), np.linspace(0.991, 0.9995, 20)])
    return np.unique(np.quantile(allv, q))


def val_table(scores, valids, onsets, h, thrs):
    rows = []
    for t in thrs:
        parts = [Q.score_call(Q.alarm_list(s, t), o, v, h) for s, v, o in zip(scores, valids, onsets)]
        a = Q.aggregate(parts)
        rows.append((t, a["fa_per_hour"], 0.0 if np.isnan(a["recall"]) else a["recall"]))
    return rows


def budget_thr(rows, budget):
    ok = [r for r in rows if not np.isnan(r[1]) and r[1] <= budget]
    if not ok:
        return max(r[0] for r in rows)
    return max(ok, key=lambda r: (r[2], -r[1]))[0]


def rate_match_thr(scores, target, iters=14):
    """Threshold on random scores whose total alarm count over these calls is closest to `target`
    (label-free: only the alarm rate of the method being compared is used)."""
    allv = np.concatenate([s[Q.monitored(len(s))] for s in scores])
    if len(allv) == 0:
        return 0.5
    lo, hi, best, best_gap = 0.0, 0.9999, 0.5, 10 ** 18
    for _ in range(iters):
        q = (lo + hi) / 2
        t = float(np.quantile(allv, q))
        cnt = sum(len(Q.alarm_list(s, t)) for s in scores)
        if abs(cnt - target) < best_gap:
            best, best_gap = t, abs(cnt - target)
        if cnt > target:
            lo = q
        else:
            hi = q
    return best


def vr_control(scores, thr, va, te, base, h, seed_key):
    """Primary random control (E8): random scores fired at the model's alarm count on the VALIDATION calls `va`
    (threshold `thr`, same cooldown), applied to the test calls `te`; N_RANDOM_SEEDS seeds
    (default_rng([2000 + r, k, h, j]) with seed_key = (r, k, h)). Returns ({cid: part averaged over the seeds},
    [per-seed list of test parts]). The averaged part carries dw_hist = mean count of credited onsets per warning
    second w = t - s - 1 (delivered warning w - PROCESSING_S)."""
    r, k, hh = seed_key
    n_val = sum(len(Q.alarm_list(scores[c], thr)) for c in va)
    acc = {c: {f: 0.0 for f in AVG_FIELDS} for c in te}
    hist = {c: {} for c in te}
    per_seed = []
    for j in range(N_RANDOM_SEEDS):
        g = np.random.default_rng([2000 + r, k, hh, j])
        rv = [g.random(base[c]["n"]) for c in va]
        rt = {c: g.random(base[c]["n"]) for c in te}
        q = rate_match_thr(rv, n_val)           # same calls, same cooldown -> same rate
        seed_parts = []
        for c in te:
            d = base[c]
            pp = Q.score_call(Q.alarm_list(rt[c], q), d["on"], d["v"], h)
            seed_parts.append(pp)
            for f in AVG_FIELDS:
                acc[c][f] += pp[f]
            for x in pp["leads"]:
                hist[c][x - 1] = hist[c].get(x - 1, 0) + 1
        per_seed.append(seed_parts)
    avg = {}
    for c in te:
        d = base[c]
        avg[c] = dict({f: acc[c][f] / N_RANDOM_SEEDS for f in AVG_FIELDS}, events=len(d["on"]),
                      hours=float(d["v"].sum()) / 3600.0, hours_all=float(Q.monitored(d["n"]).sum()) / 3600.0,
                      leads=[], delivered_warning_s=[], onsets=[int(x) for x in d["on"]],
                      onset_leads=[None] * len(d["on"]),
                      dw_hist={w: n / N_RANDOM_SEEDS for w, n in hist[c].items()})
    return avg, per_seed


def warning_hist(pl):
    """Credited onsets per warning second w = t - s - 1 (delivered warning = w - PROCESSING_S), summed over parts."""
    out = {}
    for p in pl:
        src = p.get("dw_hist")
        if src is None:
            src = {}
            for x in p["leads"]:
                src[x - 1] = src.get(x - 1, 0) + 1
        for w, n in src.items():
            out[int(w)] = out.get(int(w), 0) + n
    return dict(sorted(out.items()))


def delivered_rows(parts, B, groups, keys, extra=None):
    """Delivered-warning summary per (rule, method, h) in `keys`: N onsets, warned, the distribution of delivered
    warning (as {w: count}, delivered = w - PROCESSING_S s), and the shares warned with delivered warning >= x s
    (x in Q.DW_SHARES) with n/N and group-bootstrap CIs; for a model with a vr_ control in `parts`, the paired
    difference model - vr_ (identical resamples)."""
    W = boot_weights(groups, B)
    rows, arrs = [], {}
    for key in keys:
        if key not in parts:
            continue
        pl = parts[key]
        ev = np.array([p["events"] for p in pl], float)
        E = W @ ev
        hist = warning_hist(pl)
        row = dict(rule=key[0], method=key[1], h=key[2], onsets=int(ev.sum()),
                   warned=float(sum(p["warned"] for p in pl)),
                   n_zero_warning=float(hist.get(0, 0)),       # credited with w = 0: delivered -0.083 s (none)
                   delivered_distribution=json.dumps({f"{w - Q.PROCESSING_S:.3f}": round(n, 3)
                                                      for w, n in hist.items()}))
        dws = [x for p in pl for x in p.get("delivered_warning_s", [])]
        row["median_delivered_s"] = float(np.median(dws)) if dws else np.nan
        for x in Q.DW_SHARES:
            cnt = np.array([p[f"warned_dw{x}"] for p in pl], float)
            with np.errstate(all="ignore"):
                b = np.where(E > 0, (W @ cnt) / E, np.nan)
            arrs[(key, x)] = b
            lo, hi = ci(b)
            row.update({f"n_ge{x}": float(cnt.sum()), f"share_ge{x}": cnt.sum() / ev.sum() if ev.sum() else np.nan,
                        f"share_ge{x}_lo": lo, f"share_ge{x}_hi": hi})
        if extra:
            row.update(extra)
        rows.append(row)
    for row in rows:
        ctrl = (row["rule"], f"vr_{row['method']}", row["h"])
        if ctrl in parts and not row["method"].startswith(("vr_", "rm_")):
            for x in Q.DW_SHARES:
                key = (row["rule"], row["method"], row["h"])
                d = arrs[(key, x)] - arrs[(ctrl, x)]
                c = next(r for r in rows if (r["rule"], r["method"], r["h"]) == ctrl)
                row[f"share_ge{x}_minus_vr"] = row[f"share_ge{x}"] - c[f"share_ge{x}"]
                row[f"share_ge{x}_minus_vr_lo"], row[f"share_ge{x}_minus_vr_hi"] = ci(d)
    return rows


def ci(x):
    x = np.asarray(x, float)
    if np.isnan(x).all():
        return np.nan, np.nan
    return tuple(np.nanpercentile(x, [2.5, 97.5]))


def boot_idx(n, B):
    return np.random.default_rng(BOOT_SEED).integers(0, n, (B, n))


def boot_weights(groups, B):
    """Group-level bootstrap (E5): resample the impairment-profile groups (seed BOOT_SEED) and return how often
    each item (call) is included in each of the B resamples, shape (B, n). Every item of a drawn group is
    included. Groups are numbered in order of first appearance, so when every group holds one call this is
    exactly the call-level bootstrap of boot_idx (the same resamples, the same numbers). Callers pass the same
    groups for every method, so differences are paired."""
    groups = list(groups)
    uniq = list(dict.fromkeys(groups))
    gi = np.array([uniq.index(g) for g in groups]) if len(uniq) < len(groups) else np.arange(len(groups))
    R = np.random.default_rng(BOOT_SEED).integers(0, len(uniq), (B, len(uniq)))
    counts = np.stack([np.bincount(row, minlength=len(uniq)) for row in R])
    return counts[:, gi].astype(float)


def boot(parts, B, store=None, key=None, groups=None):
    """Point estimates and group-level bootstrap CIs (boot_weights; groups default: one per part = call-level).
    Variant b (default): duplicate alarms count as false; *_ignoredup columns: duplicates ignored. If `store` is
    given, bootstrap arrays are saved under `key` so paired differences can be taken on identical resamples."""
    n = len(parts)
    ev = np.array([p["events"] for p in parts], float)
    tp = np.array([p["warned"] for p in parts], float)
    fp = np.array([Q.false_alarms(p) for p in parts], float)
    fs = np.array([p["alarms"] - p["hit_alarms"] for p in parts], float)          # strict: every unmatched alarm
    dp = np.array([p.get("dup_alarms", 0) for p in parts], float)
    hr = np.array([p["hours"] for p in parts], float)
    ha = np.array([p.get("hours_all", p["hours"]) for p in parts], float)
    leads = [np.asarray(p["leads"], float) for p in parts]
    W = boot_weights(range(n) if groups is None else groups, B)
    EV, TP, FP, FS, DP, HR, HA = (W @ x for x in (ev, tp, fp, fs, dp, hr, ha))
    with np.errstate(all="ignore"):
        prec = np.where(TP + FP > 0, TP / (TP + FP), np.nan)
        prec_i = np.where(TP + FP - DP > 0, TP / (TP + FP - DP), np.nan)
        rec = np.where(EV > 0, TP / EV, np.nan)
        den = 2 * TP + FP + (EV - TP)
        f1 = np.where(den > 0, 2 * TP / den, np.nan)
        fa = FP / HR
        fa_s = FS / HA
        fa_i = (FP - DP) / HR
    ml = []
    for w in W.astype(int):
        cat = np.concatenate([np.tile(leads[i], w[i]) for i in np.flatnonzero(w)]) if w.any() else np.zeros(0)
        ml.append(np.median(cat) if len(cat) else np.nan)
    pt = Q.aggregate(parts)
    if store is not None:
        store[key] = dict(precision=prec, recall=rec, f1=f1, fa_per_hour=fa, fa_per_hour_strict=fa_s)
    out = dict(events=int(pt["events"]), warned=int(pt["warned"]), false_alarms=int(pt["false_alarms"]),
               deg_alarms=int(pt["deg_alarms"]), false_alarms_strict=int(pt["false_alarms_strict"]),
               dup_alarms=int(pt["dup_alarms"]), false_alarms_ignoredup=int(pt["false_alarms_ignoredup"]),
               hours=pt["hours"], hours_all=pt["hours_all"])
    for name, key_, arr in (("precision", "precision", prec), ("precision_ignoredup", "precision_ignoredup", prec_i),
                            ("recall", "recall", rec), ("f1", "f1", f1),
                            ("fa_per_hour", "fa_per_hour", fa), ("fa_per_hour_strict", "fa_per_hour_strict", fa_s),
                            ("fa_per_hour_ignoredup", "fa_per_hour_ignoredup", fa_i),
                            ("median_lead_s", "median_lead_s", np.array(ml))):
        lo, hi = ci(arr)
        out[name], out[name + "_lo"], out[name + "_hi"] = pt[key_], lo, hi
    return out


def curve_mats(sc_list, d_list, h, thr):
    n, T = len(sc_list), len(thr)
    E, hrs = np.zeros(n), np.zeros(n)
    Wm, FA = np.zeros((n, T)), np.zeros((n, T))
    for i, (s, d) in enumerate(zip(sc_list, d_list)):
        E[i], hrs[i] = len(d["on"]), d["v"].sum() / 3600.0
        for j, t in enumerate(thr):
            p = Q.score_call(Q.alarm_list(s, t), d["on"], d["v"], h)
            Wm[i, j], FA[i, j] = p["warned"], p["false_alarms"]
    return E, hrs, Wm, FA


def recall_at(rec, fa, budget):
    return np.where(fa <= budget, rec, 0.0).max(axis=1)


# ------------------------------------------------------------------ one CV repeat
def run_repeat(r, cids, base, ge, Y, keep):
    rng = np.random.default_rng(2000 + r)
    folds = make_folds(ge, rng, K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    sizes = [sum(fold_of[c] == i for c in cids) for i in range(K)]
    print(f"  repeat {r}: calls/fold {sizes}, onsets/fold {[sum(ge[g] for g in f) for f in folds]}", flush=True)
    assert max(sizes) <= 1.5 * min(sizes), f"unbalanced folds: {sizes}"
    rsc = {c: rng.random(base[c]["n"]) for c in cids}
    tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in cids}
    parts = {rule: {} for rule in RULES}
    oof, lead = {}, {}
    order, vr_seed = [], {}               # test-call order of every parts list; per-seed parts of the vr_ control
    for k in range(K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % K)]
        for h in HORIZONS:
            ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
            models = {
                "logreg": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)),
                "random_forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                        class_weight="balanced_subsample", n_jobs=-1, random_state=0),
                "hgb": HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                                      early_stopping=False, random_state=0),
                # privileged baselines: the same random forest on received-fps history only
                "telemetry_rf": RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                       class_weight="balanced_subsample", n_jobs=-1, random_state=0),
                "telemetry_rf_d0": RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                          class_weight="balanced_subsample", n_jobs=-1, random_state=0),
            }
            models = {k: v for k, v in models.items() if k in METHODS}
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            mats = {}
            for key in {FEATURES_OF.get(name, "X") for name in models}:
                mats[key] = (np.concatenate([base[c][key][base[c]["v"]] for c in tr]),
                             np.concatenate([base[c][key] for c in vt]))
            sc = {"random": rsc, "traffic_change": tcs}
            for name, m in models.items():
                Xtr, Xall = mats[FEATURES_OF.get(name, "X")]
                m.fit(Xtr, ytr)
                p = m.predict_proba(Xall)[:, 1]
                sc[name] = dict(zip(vt, np.split(p, cuts)))
            for method in METHODS:
                if method == "majority":
                    for rule in RULES:
                        for c in te:
                            d = base[c]
                            pp = Q.score_call(np.array([], int), d["on"], d["v"], h)
                            parts[rule].setdefault((method, h), []).append(pp)
                    continue
                vs = [sc[method][c] for c in va]
                vv = [base[c]["v"] for c in va]
                vo = [base[c]["on"] for c in va]
                thr = {"valF1": Q.pick_threshold(vs, vv, vo, h)}
                rows = val_table(vs, vv, vo, h, cands(vs, vv))
                for rule, b in RULES.items():
                    if b:
                        thr[rule] = budget_thr(rows, b)
                n_alarms = 0
                for rule, t in thr.items():
                    for c in te:
                        d = base[c]
                        fired = Q.alarm_list(sc[method][c], t)
                        pp = Q.score_call(fired, d["on"], d["v"], h)
                        parts[rule].setdefault((method, h), []).append(pp)
                        if rule == "valF1":
                            n_alarms += pp["alarms"]
                        if h == 1 and rule == "fa20":
                            lead.setdefault(method, {})[c] = pp
                if method in REAL:                  # second control: random scores fired at the TEST alarm count
                    tt = rate_match_thr([rsc[c] for c in te], n_alarms)
                    for c in te:
                        d = base[c]
                        fired = Q.alarm_list(rsc[c], tt)
                        parts["valF1"].setdefault((f"rm_{method}", h), []).append(
                            Q.score_call(fired, d["on"], d["v"], h))
                if method in REAL:                  # primary control (E8): the model's alarm rate on VALIDATION
                    avg, per_seed = vr_control(sc[method], thr["valF1"], va, te, base, h, (r, k, h))
                    parts["valF1"].setdefault((f"vr_{method}", h), []).extend(avg[c] for c in te)
                    slot = vr_seed.setdefault((method, h), [[] for _ in range(N_RANDOM_SEEDS)])
                    for j, sp in enumerate(per_seed):
                        slot[j].extend(sp)
                if keep:
                    for c in te:
                        oof.setdefault((method, h), {})[c] = sc[method][c]
        order.extend(te)
        print(f"  repeat {r}: fold {k + 1}/{K} done", flush=True)
    return parts, oof, lead, order, vr_seed


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--app", required=True)
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--group-by", choices=["profile", "call"], default="profile")
    ap.add_argument("--variant", choices=Q.VARIANTS, default="down",
                    help="feature variant / cache: down (primary), up, both, or combined (original pipeline)")
    ap.add_argument("--label-shift", type=int, default=0,
                    help="label at second t := original fps at t+S (labels moved S s earlier vs the packets)")
    ap.add_argument("--mask", choices=["recover", "events"], default="recover",
                    help="recover: a degraded episode lasts until fps is back above 0.8 x baseline; "
                         "events: only the detected run itself is masked (old behaviour)")
    ap.add_argument("--drop-tail-onsets", action="store_true",
                    help="sensitivity: remove onsets that begin inside the previous episode's recovery tail; "
                         "their [t-10, t-1] window is masked (alarms there are neither true nor false)")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--draw", type=int, default=None,
                    help="run only fold draw R (folds and random scores seeded 2000 + R, as repeat R) and save its "
                         "per-call results to cv_<tag>_parts.pkl for 29_combine_settings.py; overrides --repeats")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--models", nargs="+", choices=LEARNED, default=None,
                    help="learned models to train (default all); majority, random and traffic_change always run")
    ap.add_argument("--horizons", nargs="+", type=int, default=None, help="default 1 3 5")
    ap.add_argument("--call-set", choices=["all", "rtp_eligible"], default="all",
                    help="rtp_eligible: only the RTP-eligible calls (results/rtp/rtp_calls.csv), the call set of every "
                         "IP/UDP-vs-RTP comparison (PROTOCOL_V2.md section 3); forced under --setting rtp")
    Q.add_protocol_args(ap)
    a = ap.parse_args()
    proto = Q.protocol_from_args(a, allow_rtp=True)
    if proto["setting"] == "rtp":
        a.call_set = "rtp_eligible"
    global HORIZONS, METHODS, CURVE_METHODS, REAL
    if a.models:
        METHODS = [m for m in METHODS if m in ("majority", "random", "traffic_change") or m in a.models]
        CURVE_METHODS = METHODS[1:]
        REAL = [m for m in REAL if m in METHODS]
    if a.horizons:
        HORIZONS = tuple(a.horizons)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = f"{a.dataset}_{a.app}" + (f"_shift{a.label_shift}" if a.label_shift else "") + ("_droptail" if a.drop_tail_onsets else "") \
        + {"rtp": "_rtp"}.get(proto["setting"], "_rtpcalls" if a.call_set == "rtp_eligible" else "") \
        + (f"_draw{a.draw}" if a.draw is not None else "")

    man = Q.read_manifest(a.manifest)
    man = man[(man.app == a.app) & (man.dataset == a.dataset)].reset_index(drop=True)
    calls, fails = Q.load_all(man, a.cache, with_rtp=False, variant=a.variant)   # cache of the protocol's setting
    if fails:
        print(f"!! {len(fails)} calls failed to load (skipped)")
    call_set_info = dict(call_set=a.call_set, loaded=len(calls))
    if a.call_set == "rtp_eligible":
        el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
        ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
        if proto["setting"] == "rtp":            # the cache's own eligibility must agree with the frozen list
            bad = [c.call_id for c in calls if bool(c.meta.get("rtp_eligible")) != (c.call_id in ok)]
            assert not bad, f"RTP eligibility differs from results/rtp/rtp_calls.csv on {len(bad)} calls: {bad[:3]}"
        dropped = [c.call_id for c in calls if c.call_id not in ok]
        calls = [c for c in calls if c.call_id in ok]
        call_set_info.update(excluded=dropped, kept=len(calls))
        print(f"call set rtp_eligible: {len(calls)} calls kept, {len(dropped)} excluded", flush=True)
    key_of = {r["call_id"]: group_key(r, a.group_by) for _, r in man.iterrows()}
    if proto["setting"] == "rtp":
        cols = list(calls[0].X.columns)           # IP/UDP columns unchanged, then the RTP block
    else:
        cols = [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    assert all(list(c.X.columns) == list(calls[0].X.columns) for c in calls), "feature columns differ between calls"
    print(f"setting {proto['setting']}: {len(cols)} model input columns", flush=True)
    base, ge = {}, {}
    S = a.label_shift
    in_tail = 0
    for c in calls:
        fps = Q.shift_labels(c.fps, S)
        on, en, _, bases = Q.detect_events_ext(fps)
        if a.mask == "recover":
            v = Q.valid_mask_recover(fps, on, en, bases)
            ep = Q.episode_mask(fps, on, en, bases)
            tail = [t for t in on if t >= 1 and ep[t - 1]]
            in_tail += len(tail)
            if a.drop_tail_onsets and tail:
                for t in tail:
                    v[max(0, t - Q.LEAD_MAX_S):t] = False
                on = np.array([t for t in on if t not in tail], int)
        else:
            v = Q.valid_mask(fps, on, en)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=v, on=on, n=len(c.fps),
                               T=Q.telemetry_features(fps), T0=Q.telemetry_features(fps, 0),
                               br=c.X["bytes_rel10"].to_numpy(float), key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    cids = [c.call_id for c in calls]
    Y = {h: {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids} for h in HORIZONS}
    n_on = sum(len(base[c]["on"]) for c in cids)
    n_cwo = sum(len(base[c]["on"]) > 0 for c in cids)
    print(f"{tag}: {len(cids)} calls, {len(ge)} groups, {n_on} onsets in {n_cwo} calls, {a.repeats if a.draw is None else f'draw {a.draw}, 1'} repeats x {K}-fold",
          flush=True)

    sizes = pd.Series(list(key_of[c] for c in cids)).value_counts()
    groups_info = dict(groups=int(len(sizes)), calls=len(cids), calls_per_group_median=float(sizes.median()),
                       calls_per_group_max=int(sizes.max()), all_singletons=bool(sizes.max() == 1))
    print(f"bootstrap groups (impairment profiles): {groups_info}", flush=True)
    all_parts, oof0, lead0, order0, vr0 = [], None, None, None, None
    draws = [a.draw] if a.draw is not None else list(range(a.repeats))
    for i, r in enumerate(draws):
        parts, oof, lead, order_r, vrs = run_repeat(r, cids, base, ge, Y, keep=(i == 0))
        all_parts.append(parts)
        if i == 0:
            oof0, lead0, order0, vr0 = oof, lead, order_r, vrs
    groups0 = [key_of[c] for c in order0]          # E5: the same resampled profile groups for every method
    if a.draw is not None:                         # per-call results of this draw, for 29_combine_settings.py
        import pickle
        with open(out / f"cv_{tag}_parts.pkl", "wb") as f:
            pickle.dump(dict(parts=all_parts[0], order=order0, groups=groups0, draw=a.draw, app=a.app,
                             setting=proto["setting"], call_set=a.call_set, protocol=proto,
                             label_shift=a.label_shift, horizons=list(HORIZONS)), f)

    # ---- headline table (repeat 0, bootstrap CIs) + stability across repeats
    rows, f1s = [], {}
    order = lambda name: METHODS.index(name) if name in METHODS else 100 + REAL.index(name[3:])
    for rule in RULES:
        for (m, h), pl in sorted(all_parts[0][rule].items(), key=lambda kv: (order(kv[0][0]), kv[0][1])):
            rows.append(dict(rule=rule, method=m, h=h, **boot(pl, a.boot, store=f1s, key=(rule, m, h), groups=groups0)))
    head = pd.DataFrame(rows).sort_values(["rule", "h", "method"])
    head.to_csv(out / f"cv_{tag}_headline.csv", index=False)
    dkeys = [(rule, m, h) for rule in RULES for h in HORIZONS for m in REAL] + \
            [("valF1", f"{c}_{m}", h) for h in HORIZONS for m in REAL for c in ("vr", "rm")]
    flat = {(rule, m, h): pl for rule in RULES for (m, h), pl in all_parts[0][rule].items()}
    pd.DataFrame(delivered_rows(flat, a.boot, groups0, dkeys)).to_csv(out / f"cv_{tag}_delivered.csv", index=False)
    pt = {(r["rule"], r["method"], r["h"]): r for r in rows}
    pw_rows = []
    for h in HORIZONS:
        for i, aa in enumerate(REAL):                 # paired F1 differences on identical resamples
            for bb in REAL[i + 1:] + [f"vr_{aa}", f"rm_{aa}"]:
                d = f1s[("valF1", aa, h)]["f1"] - f1s[("valF1", bb, h)]["f1"]
                lo_, hi_ = ci(d)
                pw_rows.append(dict(kind="F1_valF1", h=h, budget="", a=aa, b=bb,
                                    diff=pt[("valF1", aa, h)]["f1"] - pt[("valF1", bb, h)]["f1"], lo=lo_, hi=hi_))

    stab = []
    for rule in ("valF1", "fa20"):
        for m in METHODS:
            for h in HORIZONS:
                v = [Q.aggregate(p[rule][(m, h)]) for p in all_parts]
                stab.append(dict(rule=rule, method=m, h=h,
                                 f1_mean=np.nanmean([x["f1"] for x in v]), f1_min=np.nanmin([x["f1"] for x in v]),
                                 f1_max=np.nanmax([x["f1"] for x in v]),
                                 recall_mean=np.nanmean([x["recall"] for x in v]),
                                 fa_mean=np.nanmean([x["fa_per_hour"] for x in v]),
                                 fa_min=np.nanmin([x["fa_per_hour"] for x in v]),
                                 fa_max=np.nanmax([x["fa_per_hour"] for x in v])))
    pd.DataFrame(stab).to_csv(out / f"cv_{tag}_stability.csv", index=False)

    # ---- spread of the validation-rate random control over its seeds (repeat 0)
    vr_rows = []
    for (m, h), per_seed in sorted(vr0.items()):
        ag = [Q.aggregate(pl) for pl in per_seed]
        row = dict(method=f"vr_{m}", h=h, seeds=len(ag))
        for k_ in ("f1", "recall", "fa_per_hour", "fa_per_hour_strict"):
            x = np.array([g[k_] for g in ag], float)
            row.update({f"{k_}_mean": np.nanmean(x), f"{k_}_sd": np.nanstd(x), f"{k_}_min": np.nanmin(x),
                        f"{k_}_max": np.nanmax(x)})
        vr_rows.append(row)
    pd.DataFrame(vr_rows).to_csv(out / f"cv_{tag}_vr_seeds.csv", index=False)

    # ---- oracle curves: recall vs FA/hour from pooled out-of-fold scores (repeat 0)
    d_list = [base[c] for c in cids]
    B = a.boot
    Wt = boot_weights([key_of[c] for c in cids], B)
    grid = np.logspace(0, np.log10(200), 45)
    fig, axes = plt.subplots(1, len(HORIZONS), figsize=(12.5, 3.8), sharey=True, squeeze=False)
    axes = axes[0]
    fm_rows = []
    for ax, h in zip(axes, HORIZONS):
        rec_b, rec_pt = {}, {}
        for m in CURVE_METHODS:
            sc_list = [oof0[(m, h)][c] for c in cids]
            allv = np.concatenate([s[d["v"]] for s, d in zip(sc_list, d_list)])
            thr = np.unique(np.quantile(allv, np.concatenate([np.linspace(0.3, 0.99, 70), np.linspace(0.991, 0.9995, 30)])))
            E, hrs, Wm, FA = curve_mats(sc_list, d_list, h, thr)

            def curves(W):
                ev, hr = W @ E, W @ hrs
                with np.errstate(all="ignore"):
                    return (W @ Wm) / ev[:, None], (W @ FA) / hr[:, None]
            rec1, fa1 = curves(np.ones((1, len(cids))))
            recB, faB = curves(Wt)
            rec_pt[m] = [recall_at(rec1, fa1, b)[0] for b in BUDGETS]
            rec_b[m] = np.stack([recall_at(recB, faB, b) for b in BUDGETS], axis=1)
            lo = np.array([np.percentile(recall_at(recB, faB, g), 2.5) for g in grid])
            hi = np.array([np.percentile(recall_at(recB, faB, g), 97.5) for g in grid])
            mid = np.array([recall_at(rec1, fa1, g)[0] for g in grid])
            ax.plot(grid, mid, color=COL[m], ls="--" if m == "random" else "-", lw=1.6, label=m)
            if m != "random":
                ax.fill_between(grid, lo, hi, color=COL[m], alpha=0.12, lw=0)
        for m in CURVE_METHODS:
            for j, b in enumerate(BUDGETS):
                # primary: threshold chosen on the validation fold (rule fa<b>), with the FA rate reached on test
                v, vr = pt[(f"fa{b}", m, h)], pt[(f"fa{b}", "random", h)]
                dl, du = ci(f1s[(f"fa{b}", m, h)]["recall"] - f1s[(f"fa{b}", "random", h)]["recall"])
                l, u = ci(rec_b[m][:, j])
                ol, ou = ci(rec_b[m][:, j] - rec_b["random"][:, j])
                fm_rows.append(dict(h=h, method=m, fa_budget=b, recall=v["recall"], recall_lo=v["recall_lo"],
                                    recall_hi=v["recall_hi"], fa_per_hour_test=v["fa_per_hour"],
                                    fa_per_hour_test_lo=v["fa_per_hour_lo"], fa_per_hour_test_hi=v["fa_per_hour_hi"],
                                    fa_per_hour_strict_test=v["fa_per_hour_strict"],
                                    diff_vs_random=v["recall"] - vr["recall"], diff_lo=dl, diff_hi=du,
                                    oracle_recall=rec_pt[m][j], oracle_recall_lo=l, oracle_recall_hi=u,
                                    oracle_diff_vs_random=rec_pt[m][j] - rec_pt["random"][j],
                                    oracle_diff_lo=ol, oracle_diff_hi=ou))
        for i, aa in enumerate(REAL):                 # paired recall-at-budget differences
            for bb in REAL[i + 1:]:
                for j, b in enumerate(BUDGETS):
                    d = f1s[(f"fa{b}", aa, h)]["recall"] - f1s[(f"fa{b}", bb, h)]["recall"]
                    lo_, hi_ = ci(d)
                    pw_rows.append(dict(kind="recall_at_FA", h=h, budget=b, a=aa, b=bb,
                                        diff=pt[(f"fa{b}", aa, h)]["recall"] - pt[(f"fa{b}", bb, h)]["recall"],
                                        lo=lo_, hi=hi_))
                    d = rec_b[aa][:, j] - rec_b[bb][:, j]
                    lo_, hi_ = ci(d)
                    pw_rows.append(dict(kind="oracle_recall_at_FA", h=h, budget=b, a=aa, b=bb,
                                        diff=rec_pt[aa][j] - rec_pt[bb][j], lo=lo_, hi=hi_))
        ax.set_title(f"h = {h} s", fontsize=10)
        ax.set_xlabel("false alarms per hour (log scale)")
        ax.set_xscale("log")
        ax.grid(alpha=0.25, which="both")
        ax.set_xlim(1, 200)
        ax.set_ylim(0, 1.0)
    axes[0].set_ylabel("event recall")
    axes[0].legend(fontsize=7, loc="lower right")
    fig.suptitle(f"Recall vs false-alarm rate, pooled out-of-fold scores ({a.dataset} {a.app}, {n_on} onsets; band = 95% call-bootstrap)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / f"cv_{tag}_curves.png", dpi=180)
    pd.DataFrame(fm_rows).to_csv(out / f"cv_{tag}_fa_matched.csv", index=False)
    pd.DataFrame(pw_rows).to_csv(out / f"cv_{tag}_pairwise.csv", index=False)

    # ---- cumulative lead time at the fa20 rule, h=1 model
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    lrows = []
    xs = np.arange(1, max(Q.LEAD_MAX_S, Q.WMAX + 1) + 1)
    for m in CURVE_METHODS:
        pp = [lead0[m][c] for c in cids]            # one-to-one matched leads of credited onsets
        evn = np.array([p["events"] for p in pp], float)
        C = np.array([[np.sum(np.array(p["leads"]) >= xx) for xx in xs] for p in pp], float)
        bt = boot(pp, B, groups=[key_of[c] for c in cids])
        recx = C.sum(0) / evn.sum()
        recb = (Wt @ C) / (Wt @ evn)[:, None]
        lo, hi = np.percentile(recb, [2.5, 97.5], axis=0)
        ax.step(xs, recx, where="mid", color=COL[m], ls="--" if m == "random" else "-", lw=1.6,
                label=f"{m} ({bt['fa_per_hour']:.0f} FA/h)")
        if m != "random":
            ax.fill_between(xs, lo, hi, step="mid", color=COL[m], alpha=0.12, lw=0)
        for x_, r_, l_, u_ in zip(xs, recx, lo, hi):
            lrows.append(dict(method=m, lead_at_least_s=int(x_), recall=r_, lo=l_, hi=u_, fa_per_hour=bt["fa_per_hour"]))
    ax.set_xlabel("warning lead time >= x seconds")
    ax.set_ylabel("fraction of onsets warned")
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7)
    ax.set_title(f"Cumulative lead time, {a.dataset} {a.app} (h=1 model, FA budget 20/h on val)", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / f"cv_{tag}_leadcdf.png", dpi=180)
    pd.DataFrame(lrows).to_csv(out / f"cv_{tag}_leadcdf.csv", index=False)

    meta = Q.provenance(dict(
        args=vars(a), n_calls=len(cids), n_groups=len(ge), n_onsets=n_on, calls_with_onset=n_cwo,
        call_set=call_set_info, n_model_inputs=len(cols), model_inputs=cols,
        telemetry_baseline=f"telemetry_rf: random forest on received-fps labels up to row s - {Q.TELEMETRY_DELAY_S} "
                           "(Q.telemetry_features); privileged, not deployable, not an upper bound",
        descriptive=Q.is_descriptive(n_cwo),
        descriptive_rule=f"< {Q.MIN_CALLS_WITH_ONSET} calls with an onset: counts and point estimates only",
        seeds=dict(folds_and_random_scores=[2000 + r for r in draws], bootstrap=BOOT_SEED), draws=draws,
        horizons=list(HORIZONS), folds=K, fa_budgets=list(RULES.values()), curve_budgets=list(BUDGETS),
        threshold_rule="valF1: max event-F1 on validation fold, ties -> fewer false alarms (Q.pick_threshold)",
        alarm_policy="label-free: Q.alarm_list (threshold, 5 s cooldown, every second after the first 10 s)",
        protocol=proto,
        matching=("one-to-one, earliest unused alarm per onset; window " + {
                      "corrected": f"corrected: alarm on row s credited for an onset at s + h + 1 <= t <= s + {Q.WMAX} + 1",
                      "exact": "exact: alarm on row s credited only for an onset at t = s + h + 1",
                      "v1": "v1: rows [t-10, t-h]"}[proto["window"]]
                  + "; any alarm (also in masked seconds); unmatched alarms in masked seconds = deg_alarms (not "
                    "false); duplicates counted false (variant b) with *_ignoredup columns for variant a; "
                    "fa_per_hour_strict = all unmatched / all monitored hours; delivered warning = lead - 1 - "
                    f"{Q.PROCESSING_S} s"),
        degraded_mask=a.mask, recover_frac=Q.RECOVER_FRAC if a.mask == "recover" else None,
        onsets_inside_previous_episode_tail=in_tail, tail_onsets_dropped=bool(a.drop_tail_onsets),
        bootstrap_groups=groups_info,
        bootstrap="group-level: impairment-profile groups resampled (E5), the same groups for every method",
        random_control_primary=f"vr_<method>: random scores fired at the model's valF1 alarm count on the "
                               f"VALIDATION fold (same calls, same cooldown), averaged over {N_RANDOM_SEEDS} seeds (E8)",
        rate_matched_random="rm_<method> (second control): random scores fired at the method's valF1 alarm count "
                            "on the TEST fold (label-free)",
        label_shift_s=a.label_shift, variant=a.variant))
    (out / f"cv_{tag}_meta.json").write_text(json.dumps(meta, indent=2, default=str))

    # ---- console summary
    pd.set_option("display.width", 220)
    show = head[head.rule == "valF1"][["method", "h", "events", "warned", "false_alarms", "precision", "recall", "recall_lo",
                                       "recall_hi", "f1", "f1_lo", "f1_hi", "fa_per_hour", "median_lead_s"]]
    print("\n== valF1 rule (threshold = max event-F1 on validation fold) ==")
    print(show.round(2).to_string(index=False))
    print("\n== recall at FA/h budgets: threshold on validation (recall, fa_per_hour_test) and oracle (pooled OOF curve) ==")
    print(pd.DataFrame(fm_rows).round(2).to_string(index=False))
    print("\nNOTE: CIs are a group-level bootstrap over impairment-profile groups of the pooled test calls.")


if __name__ == "__main__":
    main()
