"""Shared helpers for the final-report analyses (docs/FINAL_EXPERIMENTS_PROTOCOL.md) that read the score store of
42_score_store.py: call data, stored scores, per-call scoring, five-draw means with paired cluster-bootstrap CIs."""
import importlib.util
import json
import pickle
import re
import time
from pathlib import Path

import numpy as np

import qoe_common as Q

_spec = importlib.util.spec_from_file_location("s42", Path(__file__).with_name("42_score_store.py"))
s42 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s42)
cv = s42.cv

STORE = Path("results/final/scores")
OUT = Path("results/final")
DRAWS = range(5)
B = 2000                       # profile-level bootstrap (T1 onward); each profile is one call within an application
CACHE = __import__("os").path.expanduser(__import__("os").environ.get("QOE_CACHE", "~/Downloads/vcaml_cache"))
# feature-cache prefix (set QOE_CACHE; reproduce_final.sh requires it)


def load_base(app, cache=CACHE):
    base, _, cids, _ = s42.load_app(app, "ipudp", cache)
    return base, cids


def load_store(app, setting="ipudp", draw=0, shuffle=False):
    with open(STORE / f"{app}_{setting}{'_shuffle' if shuffle else ''}_draw{draw}.pkl", "rb") as fh:
        return pickle.load(fh)


def test_scores(store, meth, h):
    """cid -> (test score array, fold k)."""
    out = {}
    for k, fk in store["folds"].items():
        for c in fk["te"]:
            out[c] = (fk["scores"][(meth, h)][c], k)
    return out


def parts_for(store, base, meth, h, rule, onsets=None, valid=None):
    """Per-call score_call parts of the test calls for a stored method and validation rule. `onsets` / `valid`
    (cid -> array) replace the true onsets / mask (negative controls, decline-start scoring)."""
    out = {}
    for k, fk in store["folds"].items():
        thr = fk["thr"][(meth, h)][rule]
        for c in fk["te"]:
            on = base[c]["on"] if onsets is None else onsets[c]
            v = base[c]["v"] if valid is None else valid[c]
            out[c] = Q.score_call(Q.alarm_list(fk["scores"][(meth, h)][c], thr), on, v, h)
    return out


def weights(n, B=B):
    """Call-level (= profile-level within an application) bootstrap weights, seed 12345, calls sorted by id."""
    return cv.boot_weights(range(n), B) if B == 1000 else _weights(n, B)


def _weights(n, B):
    R = np.random.default_rng(cv.BOOT_SEED).integers(0, n, (B, n))
    return np.stack([np.bincount(r, minlength=n) for r in R]).astype(float)


def sums(parts, ids):
    g = lambda f: np.array([f(parts[c]) for c in ids], float)
    return dict(ev=g(lambda p: p["events"]), tp=g(lambda p: p["warned"]), d3=g(lambda p: p["warned_dw3"]),
                d5=g(lambda p: p["warned_dw5"]), fp=g(Q.false_alarms), hr=g(lambda p: p["hours"]),
                al=g(lambda p: p["alarms"]))


def metrics(S, W):
    EV, TP, D3, D5, FP, HR = (W @ S[k] for k in ("ev", "tp", "d3", "d5", "fp", "hr"))
    with np.errstate(all="ignore"):
        return dict(share_ge3=np.where(EV > 0, D3 / EV, np.nan), share_ge5=np.where(EV > 0, D5 / EV, np.nan),
                    recall=np.where(EV > 0, TP / EV, np.nan), fa_per_hour=FP / HR,
                    precision=np.where(TP + FP > 0, TP / (TP + FP), np.nan))


def five_draw(parts_by_draw, ids, W):
    """parts_by_draw: list over draws of cid -> part. Returns metric -> (mean point, per-draw points, bootstrap array
    of the five-draw mean)."""
    one = np.ones((1, len(ids)))
    pts, bss = [], []
    for P in parts_by_draw:
        S = sums(P, ids)
        pts.append({k: float(v[0]) for k, v in metrics(S, one).items()})
        bss.append(metrics(S, W))
    out = {}
    for k in pts[0]:
        p = np.array([x[k] for x in pts])
        out[k] = (float(np.nanmean(p)), p, np.nanmean(np.stack([b[k] for b in bss]), axis=0))
    return out


def ci(x):
    return cv.ci(x)


def fields(cid):
    m = re.search(r"-(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)-(\d+)$", cid)
    return [int(x) for x in m.groups()]


def write_meta(path, task, t0, extra=None):
    d = dict(task=task, bootstrap=f"profile-level (= call-level within an application), B = {B}, seed {cv.BOOT_SEED}",
             fold_draw_seeds=[2000 + r for r in DRAWS], model=dict(random_forest=s42.RF_SETTINGS),
             wall_clock_s=round(time.time() - t0, 1))
    if extra:
        d.update(extra)
    Path(path).write_text(json.dumps(Q.provenance(d), indent=2, default=str))
