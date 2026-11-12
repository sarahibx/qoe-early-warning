"""Shared driver for the follow-up experiments (09_feature_importance, 10_estimator_baseline, 11_transfer).

Reuses the fold builder, threshold rule, scoring and bootstrap of 05_cv_eval.py so every number is
produced exactly like the main results: grouped folds over impairment profiles, test = fold k,
validation = fold k+1, train = the rest; valF1 threshold picked on the validation fold; one-to-one
scoring with the 0.8x recovery mask; call-level bootstrap with BOOT_SEED (identical resamples for every
method, so paired differences are valid).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

import qoe_common as Q

_spec = importlib.util.spec_from_file_location("cv05", Path(__file__).with_name("05_cv_eval.py"))
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)

HORIZONS = cv.HORIZONS
K = cv.K
BUDGETS = cv.BUDGETS


def load_base(manifest, apps, cache, dataset="in_lab", variant="down", shift=0):
    """Per-call arrays for every call of `apps`, with the same labels/masks as 05_cv_eval.
    shift: label shift in seconds (int, or dict app -> int)."""
    man = Q.read_manifest(manifest)
    man = man[(man.app.isin(apps)) & (man.dataset == dataset)].reset_index(drop=True)
    calls, fails = Q.load_all(man, cache, with_rtp=False, variant=variant)
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base = {}
    for c in calls:
        fps = Q.shift_labels(c.fps, shift.get(c.app, 0) if isinstance(shift, dict) else shift)
        on, en, _, bs = Q.detect_events_ext(fps)
        v = Q.valid_mask_recover(fps, on, en, bs)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=v, on=on, n=len(c.fps), fps=fps,
                               br=c.X["bytes_rel10"].to_numpy(float), key=key_of[c.call_id], app=c.app)
    Y = {h: {cid: Q.make_targets(d["n"], d["on"], h, Q.LEAD_MAX_S) for cid, d in base.items()} for h in HORIZONS}
    return base, cols, Y, fails


def folds_for(cids, base, seed=2000, balance_ids=None):
    """Grouped folds over profile ids; onsets balanced over `balance_ids` (default: all cids)."""
    ge = {}
    bal = set(cids if balance_ids is None else balance_ids)
    for c in cids:
        k = base[c]["key"]
        ge[k] = ge.get(k, 0) + (len(base[c]["on"]) if c in bal else 0)
    folds = cv.make_folds(ge, np.random.default_rng(seed), K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    return {c: k_of[base[c]["key"]] for c in cids}


def fold_thresholds(sc, base, va, h, rules=("valF1",)):
    """Thresholds chosen on the validation calls `va` only: valF1 (Q.pick_threshold) and fa<b> (largest
    validation recall with <= b false alarms/h, 05_cv_eval.budget_thr on val_table)."""
    vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
    thr = {}
    if "valF1" in rules:
        thr["valF1"] = Q.pick_threshold(vs, vv, vo, h)
    budgets = [r for r in rules if r.startswith("fa")]
    if budgets:
        rows = cv.val_table(vs, vv, vo, h, cv.cands(vs, vv))
        for r in budgets:
            thr[r] = cv.budget_thr(rows, int(r[2:]))
    return thr


BUDGET_RULES = tuple(f"fa{b}" for b in cv.BUDGETS)


def score_fold(sc, base, va, te, h, fixed=False, rules=None):
    """Thresholds on `va` (validation), alarms and scores on `te`. If fixed, `sc` values are already 0/1 alarm
    flags and no threshold is tuned (always a plain list). Alarms come from Q.alarm_list (label-free); the label
    mask is used only by Q.score_call. Returns the per-call parts for te; with `rules` (e.g.
    ("valF1",) + BUDGET_RULES) a dict rule -> parts."""
    def parts(t):
        return [Q.score_call(Q.alarm_list(sc[c], t), base[c]["on"], base[c]["v"], h) for c in te]
    if fixed:
        return parts(0.5)
    if rules is None:
        return parts(fold_thresholds(sc, base, va, h)["valF1"])
    return {r: parts(t) for r, t in fold_thresholds(sc, base, va, h, rules).items()}


def budget_summary(parts20, B, store, key):
    """Recall at 20 FA/h with the threshold chosen on validation (fa20 rule) and the FA/h reached on test.
    Bootstrap arrays go to store[key]["r20"] (recall) for paired differences; store[key]["r20_pt"] = point."""
    st = {}
    s = cv.boot(parts20, B, store=st, key=0)
    store.setdefault(key, {})
    store[key]["r20"], store[key]["r20_pt"] = st[0]["recall"], s["recall"]
    return dict(recall_at20=s["recall"], recall_at20_lo=s["recall_lo"], recall_at20_hi=s["recall_hi"],
                fa_at20=s["fa_per_hour"], fa_at20_strict=s["fa_per_hour_strict"])


def curve_recall(oof, base, cids, h, B):
    """ORACLE recall at BUDGETS false alarms/h read off the pooled out-of-fold test-score curve (threshold set on
    test), with bootstrap arrays. The deployable version is score_fold(..., rules=BUDGET_RULES)."""
    d_list = [base[c] for c in cids]
    sc_list = [oof[c] for c in cids]
    allv = np.concatenate([s[d["v"]] for s, d in zip(sc_list, d_list)])
    thr = np.unique(np.quantile(allv, np.concatenate([np.linspace(0.3, 0.99, 70), np.linspace(0.991, 0.9995, 30)])))
    E, hrs, Wm, FA = cv.curve_mats(sc_list, d_list, h, thr)
    Wt = cv.boot_weights([base[c]["key"] for c in cids], B)         # E5: impairment-profile groups

    def curves(W):
        ev, hr = W @ E, W @ hrs
        with np.errstate(all="ignore"):
            return (W @ Wm) / ev[:, None], (W @ FA) / hr[:, None]
    r1, f1 = curves(np.ones((1, len(cids))))
    rb, fb = curves(Wt)
    pt = {b: float(cv.recall_at(r1, f1, b)[0]) for b in BUDGETS}
    bs = {b: cv.recall_at(rb, fb, b) for b in BUDGETS}
    return pt, bs


def draw_stats(parts, order, B, metrics=("f1", "recall", "precision", "fa_per_hour", "fa_per_hour_strict"),
               group_of=None):
    """Point estimates and bootstrap arrays per key, with calls re-sorted by id so that the resampled calls are the
    same in every fold draw (needed to average a statistic over draws). parts: key -> list of per-call parts in
    the order of the call ids `order`. Returns key -> {metric: (point, bootstrap array)}."""
    pos = {c: i for i, c in enumerate(order)}
    srt = sorted(order)
    out = {}
    for key, pl in parts.items():
        st = {}
        b = cv.boot([pl[pos[c]] for c in srt], B, store=st, key=0,
                    groups=None if group_of is None else [group_of[c] for c in srt])
        out[key] = {m: (b[m], st[0][m]) for m in metrics}
    return out


def summarise(parts, B, store, key):
    return cv.boot(parts, B, store=store, key=key)


def ci(x):
    return cv.ci(x)
