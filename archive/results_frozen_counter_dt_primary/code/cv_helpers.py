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


def score_fold(sc, base, va, te, h, fixed=False):
    """Pick the valF1 threshold on `va` scores and score `te`. If fixed, `sc` values are already 0/1 alarms flags
    and no threshold is tuned. Returns list of per-call parts for te."""
    if fixed:
        t = 0.5
    else:
        t = Q.pick_threshold([sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va], h)
    return [Q.score_call(Q.fire_alarms(sc[c] >= t, base[c]["v"]), base[c]["on"], base[c]["v"], h) for c in te]


def curve_recall(oof, base, cids, h, B):
    """Recall at BUDGETS false alarms/h read off the pooled out-of-fold score curve, with bootstrap arrays."""
    d_list = [base[c] for c in cids]
    sc_list = [oof[c] for c in cids]
    allv = np.concatenate([s[d["v"]] for s, d in zip(sc_list, d_list)])
    thr = np.unique(np.quantile(allv, np.concatenate([np.linspace(0.3, 0.99, 70), np.linspace(0.991, 0.9995, 30)])))
    E, hrs, Wm, FA = cv.curve_mats(sc_list, d_list, h, thr)
    idx = cv.boot_idx(len(cids), B)
    Wt = np.stack([np.bincount(row, minlength=len(cids)) for row in idx]).astype(float)

    def curves(W):
        ev, hr = W @ E, W @ hrs
        with np.errstate(all="ignore"):
            return (W @ Wm) / ev[:, None], (W @ FA) / hr[:, None]
    r1, f1 = curves(np.ones((1, len(cids))))
    rb, fb = curves(Wt)
    pt = {b: float(cv.recall_at(r1, f1, b)[0]) for b in BUDGETS}
    bs = {b: cv.recall_at(rb, fb, b) for b in BUDGETS}
    return pt, bs


def summarise(parts, B, store, key):
    return cv.boot(parts, B, store=store, key=key)


def ci(x):
    return cv.ci(x)
